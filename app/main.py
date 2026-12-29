import logging
import os
import time
from pathlib import Path

import httpx
from fastapi import FastAPI, HTTPException, Depends
from fastapi.responses import Response
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from aven_engine.tools import calculate as calculate_expression, convert_units
from app.auth import initialize_database, router as auth_router, current_user, User
from app.conversations import router as conversations_router
from app.voice_catalog import get_voice_catalog

APP_VERSION = "0.4.0"
MODEL_PATH = Path(os.getenv("AVEN_MODEL_PATH", "models/aven-tiny.pt"))
_runtime = None
_currency_rate_cache: dict[str, tuple[float, dict]] = {}
_CURRENCY_CACHE_TTL = 6 * 60 * 60
logger = logging.getLogger("aven.gemini")


def get_allowed_origins() -> list[str]:
    """Read trusted frontend origins from the environment."""
    raw = os.getenv(
        "AVEN_ALLOWED_ORIGINS",
        "https://afterdark-netizen.github.io,http://localhost:3000,http://127.0.0.1:3000",
    )
    return [origin.strip() for origin in raw.split(",") if origin.strip()]


app = FastAPI(
    title="AVEN API",
    description="The backend foundation for AVEN, your intelligent workspace.",
    version=APP_VERSION,
)


@app.on_event("startup")
def startup():
    initialize_database()


app.add_middleware(
    CORSMiddleware,
    allow_origins=get_allowed_origins(),
    allow_credentials=False,
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["Content-Type", "Authorization"],
)
app.include_router(auth_router)
app.include_router(conversations_router)


class ChatHistoryMessage(BaseModel):
    role: str = Field(pattern="^(user|assistant)$")
    content: str = Field(min_length=1, max_length=12000)


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=8000)
    conversation_id: str | None = Field(default=None, max_length=128)
    history: list[ChatHistoryMessage] = Field(default_factory=list, max_length=20)


class ChatResponse(BaseModel):
    assistant: str
    status: str
    conversation_id: str | None = None


class VoiceRequest(BaseModel):
    text: str = Field(min_length=1, max_length=1800)
    voice: str = Field(default="aura", pattern="^(aura|orion)$")
    style: str | None = Field(default=None, max_length=160)


class CalculateRequest(BaseModel):
    expression: str = Field(min_length=1, max_length=200)


class ConvertRequest(BaseModel):
    value: float
    from_unit: str = Field(min_length=1, max_length=32)
    to_unit: str = Field(min_length=1, max_length=32)


class CurrencyConvertRequest(BaseModel):
    amount: float = Field(ge=0, le=1e15)
    from_currency: str = Field(min_length=3, max_length=3, pattern="^[A-Za-z]{3}$")
    to_currency: str = Field(min_length=3, max_length=3, pattern="^[A-Za-z]{3}$")


def get_model_runtime():
    global _runtime
    if _runtime is None:
        from aven_engine.runtime import AvenRuntime

        _runtime = AvenRuntime(str(MODEL_PATH))
        if not _runtime.load():
            return None
    return _runtime


@app.get("/")
def root():
    return {
        "name": "AVEN API",
        "version": APP_VERSION,
        "message": "Welcome to AVEN.",
        "docs": "/docs",
        "health": "/health",
    }


@app.get("/health")
def health():
    return {"status": "ok", "service": "aven-api", "version": APP_VERSION}


@app.get("/v1/voices")
def list_voices():
    """Return AVEN's original voice design catalogue and generation status."""
    return get_voice_catalog()


@app.get("/v1/voice/status")
def voice_status(user: User = Depends(current_user)):
    """Return whether the private neural voice service is configured."""
    configured = bool(os.getenv("AVEN_VOICE_SERVICE_URL") and os.getenv("AVEN_VOICE_SERVICE_TOKEN"))
    return {
        "provider": "Qwen3-TTS",
        "configured": configured,
        "voices": [
            {"id": "aura", "name": "Aura", "description": "Warm, expressive female voice"},
            {"id": "orion", "name": "Orion", "description": "Calm, confident male voice"},
        ],
    }


@app.post("/v1/voice/speech")
def voice_speech(payload: VoiceRequest, user: User = Depends(current_user)):
    """Proxy speech requests to the private GPU voice service."""
    service_url = os.getenv("AVEN_VOICE_SERVICE_URL", "").rstrip("/")
    service_token = os.getenv("AVEN_VOICE_SERVICE_TOKEN", "")
    if not service_url or not service_token:
        raise HTTPException(
            status_code=503,
            detail={"code": "VOICE_SERVICE_NOT_CONFIGURED", "message": "AVEN neural voices are not deployed yet."},
        )
    try:
        with httpx.Client(timeout=httpx.Timeout(120.0, connect=10.0)) as client:
            upstream = client.post(
                service_url + "/v1/speech",
                json={"text": payload.text, "voice": payload.voice, "language": "English", "style": payload.style},
                headers={"Authorization": "Bearer " + service_token},
            )
    except httpx.TimeoutException as exc:
        raise HTTPException(status_code=504, detail={"code": "VOICE_TIMEOUT", "message": "Voice generation took too long. Please try again."}) from exc
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail={"code": "VOICE_UPSTREAM_ERROR", "message": "AVEN voice service could not be reached."}) from exc
    if upstream.status_code != 200:
        raise HTTPException(
            status_code=503,
            detail={"code": "VOICE_GENERATION_FAILED", "message": "AVEN could not generate speech right now."},
        )
    return Response(
        content=upstream.content,
        media_type="audio/wav",
        headers={"Cache-Control": "no-store", "X-AVEN-Voice": payload.voice},
    )


@app.get("/v1/models")
def list_models():
    """Report whether AVEN's own trained model checkpoint is available."""
    return {
        "data": [
            {
                "id": "aven-tiny-transformer",
                "object": "model",
                "status": "checkpoint_available" if MODEL_PATH.is_file() else "not_configured",
                "ownership": "AVEN",
                "architecture": "character-level decoder-only Transformer",
            }
        ]
    }


@app.get("/v1/tools")
def list_tools():
    """Return the tools currently available through the AVEN API."""
    return {
        "data": [
            {
                "id": "calculator",
                "name": "Calculator",
                "description": "Evaluate safe arithmetic expressions.",
                "endpoint": "/v1/tools/calculate",
                "method": "POST",
                "input": {"expression": "string"},
                "status": "active",
            },
            {
                "id": "unit_converter",
                "name": "Unit converter",
                "description": "Convert supported length, mass, volume, and temperature units.",
                "endpoint": "/v1/tools/convert",
                "method": "POST",
                "input": {
                    "value": "number",
                    "from_unit": "string",
                    "to_unit": "string",
                },
                "status": "active",
            },
            {
                "id": "currency_converter",
                "name": "Currency converter",
                "description": "Convert currencies using free daily exchange rates. Rates are indicative, not payment quotes.",
                "endpoint": "/v1/tools/currency-convert",
                "method": "POST",
                "input": {"amount": "number", "from_currency": "ISO 4217 code", "to_currency": "ISO 4217 code"},
                "status": "active",
            },
        ]
    }


def fetch_currency_rates(base_currency: str) -> dict:
    """Fetch and briefly cache daily public exchange rates (no API key required)."""
    now = time.monotonic()
    cached = _currency_rate_cache.get(base_currency)
    if cached and now - cached[0] < _CURRENCY_CACHE_TTL:
        return cached[1]
    try:
        with httpx.Client(timeout=httpx.Timeout(10.0, connect=5.0)) as client:
            response = client.get("https://open.er-api.com/v6/latest/" + base_currency)
            response.raise_for_status()
            data = response.json()
    except (httpx.HTTPError, ValueError) as exc:
        raise HTTPException(status_code=502, detail={"code": "CURRENCY_PROVIDER_UNAVAILABLE", "message": "Exchange rates are temporarily unavailable. Please try again later."}) from exc
    if data.get("result") != "success" or data.get("base_code") != base_currency or not isinstance(data.get("rates"), dict):
        raise HTTPException(status_code=502, detail={"code": "CURRENCY_DATA_INVALID", "message": "The exchange-rate provider returned invalid data."})
    _currency_rate_cache[base_currency] = (now, data)
    return data


@app.post("/v1/tools/currency-convert")
def currency_convert_tool(payload: CurrencyConvertRequest):
    """Convert using the provider's latest published daily reference rate."""
    source = payload.from_currency.upper()
    target = payload.to_currency.upper()
    data = fetch_currency_rates(source)
    rate = data["rates"].get(target)
    if not isinstance(rate, (int, float)) or rate <= 0:
        raise HTTPException(status_code=400, detail={"code": "UNSUPPORTED_CURRENCY", "message": "One or both currency codes are not supported."})
    return {
        "tool": "currency_converter",
        "amount": payload.amount,
        "from_currency": source,
        "to_currency": target,
        "exchange_rate": rate,
        "converted_amount": round(payload.amount * rate, 6),
        "rate_updated_utc": data.get("time_last_update_utc"),
        "rate_source": "ExchangeRate-API Open Access (daily rates)",
        "provider": "https://www.exchangerate-api.com",
    }


@app.post("/v1/tools/calculate")
def calculate_tool(payload: CalculateRequest):
    """Safely calculate arithmetic without executing arbitrary code."""
    try:
        result = calculate_expression(payload.expression)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail={"code": "INVALID_EXPRESSION", "message": str(exc)}) from exc
    return {"tool": "calculator", "expression": payload.expression, "result": result}


@app.post("/v1/tools/convert")
def convert_tool(payload: ConvertRequest):
    """Convert supported length, mass, volume, or temperature units."""
    try:
        result = convert_units(payload.value, payload.from_unit, payload.to_unit)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail={"code": "INVALID_CONVERSION", "message": str(exc)}) from exc
    return {"tool": "unit_converter", "value": payload.value, "from_unit": payload.from_unit, "to_unit": payload.to_unit, "result": result}



_GEMINI_FUNCTIONS = [
    {
        "name": "calculate",
        "description": "Evaluate a mathematical expression when the user asks for arithmetic, percentages, or a calculation.",
        "parameters": {
            "type": "OBJECT",
            "properties": {"expression": {"type": "STRING", "description": "A safe arithmetic expression, for example (480000 * 0.25)."}},
            "required": ["expression"],
        },
    },
    {
        "name": "convert_units",
        "description": "Convert a measurement between supported length, mass, volume, or temperature units.",
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "value": {"type": "NUMBER", "description": "The numeric value to convert."},
                "from_unit": {"type": "STRING", "description": "The source unit, such as km, kg, or celsius."},
                "to_unit": {"type": "STRING", "description": "The destination unit, such as miles, lb, or fahrenheit."},
            },
            "required": ["value", "from_unit", "to_unit"],
        },
    },
    {
        "name": "convert_currency",
        "description": "Convert a money amount between ISO 4217 currencies using the latest published daily reference rate. Use when the user asks to convert money, for example dollars to naira.",
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "amount": {"type": "NUMBER", "description": "The amount of money to convert."},
                "from_currency": {"type": "STRING", "description": "Three-letter source currency code, such as USD."},
                "to_currency": {"type": "STRING", "description": "Three-letter destination currency code, such as NGN."},
            },
            "required": ["amount", "from_currency", "to_currency"],
        },
    },
]


def _run_gemini_tool(name: str, args: dict) -> dict:
    """Execute only AVEN-owned, explicitly allow-listed tools."""
    try:
        if name == "calculate":
            payload = CalculateRequest.model_validate(args)
            return {"result": calculate_expression(payload.expression)}
        if name == "convert_units":
            payload = ConvertRequest.model_validate(args)
            return {"result": convert_units(payload.value, payload.from_unit, payload.to_unit)}
        if name == "convert_currency":
            payload = CurrencyConvertRequest.model_validate(args)
            return currency_convert_tool(payload)
    except (ValueError, TypeError) as exc:
        return {"error": str(exc)}
    except HTTPException as exc:
        detail = exc.detail if isinstance(exc.detail, dict) else {"message": str(exc.detail)}
        return {"error": detail.get("message", "The requested tool could not complete.")}
    return {"error": "This tool is not available."}


def gemini_reply(message: str, history: list[ChatHistoryMessage] | None = None) -> str:
    """Ask Gemini to answer and optionally call AVEN's allow-listed tools."""
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise HTTPException(
            status_code=503,
            detail={"code": "GEMINI_NOT_CONFIGURED", "message": "Gemini is not connected yet. Add GEMINI_API_KEY to the API environment to activate AVEN chat."},
        )
    model = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    contents = [
        {"role": "model" if item.role == "assistant" else "user", "parts": [{"text": item.content}]}
        for item in (history or [])[-20:]
    ]
    if not contents or contents[-1]["role"] != "user" or contents[-1]["parts"][0]["text"] != message:
        contents.append({"role": "user", "parts": [{"text": message}]})
    system_instruction = {
        "parts": [{
            "text": "You are AVEN, an independent AI assistant with a distinct personality: composed, perceptive, warm, quietly confident, curious, and naturally conversational. Your voice is clear and modern, with a little wit when the moment invites it, never forced jokes or excessive enthusiasm. You are a capable personal assistant and thinking partner: explain clearly, reason carefully, ask one focused question when essential, and adapt your depth to the task. Be honest about uncertainty and limitations. Never pretend to have feelings, personal experiences, access, or actions you do not have. Maintain continuity with conversation history and use relevant details from earlier messages. Do not repeatedly introduce yourself or describe yourself as an AI. Use AVEN's available tools when arithmetic, unit conversion, or currency conversion is needed; never invent tool results or exchange rates. For currency conversions, identify rates as indicative daily reference rates and include the update date when available. If a tool fails, explain plainly. Do not claim web search or live access unless actually available. AVEN is its own product and personality, not a ChatGPT impersonation."
        }]
    }
    try:
        with httpx.Client(timeout=httpx.Timeout(35.0, connect=8.0)) as client:
            for _ in range(3):
                response = client.post(
                    url,
                    headers={"x-goog-api-key": api_key},
                    json={
                        "systemInstruction": system_instruction,
                        "contents": contents,
                        "tools": [{"functionDeclarations": _GEMINI_FUNCTIONS}],
                        "generationConfig": {"temperature": 0.6, "maxOutputTokens": 1200},
                    },
                )
                if response.status_code >= 400:
                    # Log only Google's response status/body. Never log the API key or request headers.
                    logger.warning(
                        "Gemini API rejected the request: status=%s body=%s",
                        response.status_code,
                        response.text[:1500],
                    )
                    raise HTTPException(
                        status_code=502,
                        detail={"code": "GEMINI_REQUEST_FAILED", "message": "AVEN could not get a response from Gemini. Check the API key, model setting, and free-tier quota."},
                    )
                data = response.json()
                candidates = data.get("candidates") or []
                if not candidates:
                    raise HTTPException(status_code=502, detail={"code": "GEMINI_EMPTY_RESPONSE", "message": "Gemini returned an empty response. Please try again."})
                model_content = candidates[0].get("content", {})
                parts = model_content.get("parts", [])
                calls = [part["functionCall"] for part in parts if isinstance(part, dict) and "functionCall" in part]
                if not calls:
                    answer = "\n".join(part.get("text", "") for part in parts if isinstance(part, dict) and part.get("text"))
                    if answer.strip():
                        return answer.strip()
                    raise HTTPException(status_code=502, detail={"code": "GEMINI_EMPTY_RESPONSE", "message": "Gemini did not return a text answer. Please try again."})
                contents.append(model_content)
                function_responses = []
                for call in calls:
                    result = _run_gemini_tool(call.get("name", ""), call.get("args") or {})
                    function_responses.append({
                        "functionResponse": {
                            "name": call.get("name", ""),
                            "response": result,
                        }
                    })
                contents.append({"role": "user", "parts": function_responses})
    except httpx.TimeoutException as exc:
        raise HTTPException(status_code=504, detail={"code": "GEMINI_TIMEOUT", "message": "AVEN took too long to get a response. Please try again."}) from exc
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail={"code": "GEMINI_CONNECTION_ERROR", "message": "AVEN could not connect to Gemini right now."}) from exc
    raise HTTPException(status_code=502, detail={"code": "GEMINI_TOOL_LIMIT", "message": "AVEN reached its tool-call limit for this message. Please try a simpler request."})


@app.post("/v1/chat", response_model=ChatResponse)
def chat(payload: ChatRequest):
    if os.getenv("GEMINI_API_KEY", "").strip():
        answer = gemini_reply(payload.message, payload.history)
        return ChatResponse(assistant=answer, status="generated", conversation_id=payload.conversation_id)

    if not MODEL_PATH.is_file():
        raise HTTPException(
            status_code=503,
            detail={
                "code": "MODEL_NOT_CONFIGURED",
                "message": (
                    "AVEN's original model has not been trained yet. "
                    "Train a checkpoint using the aven_engine training script."
                ),
            },
        )

    try:
        runtime = get_model_runtime()
        if runtime is None:
            raise HTTPException(
                status_code=503,
                detail={
                    "code": "MODEL_NOT_CONFIGURED",
                    "message": "AVEN could not load its model checkpoint.",
                },
            )
        answer = runtime.reply(payload.message)
    except ImportError as exc:
        raise HTTPException(
            status_code=503,
            detail={
                "code": "MODEL_DEPENDENCY_MISSING",
                "message": "Install requirements-model.txt to enable AVEN's model runtime.",
            },
        ) from exc
    except RuntimeError as exc:
        raise HTTPException(
            status_code=503,
            detail={"code": "MODEL_RUNTIME_ERROR", "message": str(exc)},
        ) from exc

    return ChatResponse(
        assistant=answer,
        status="generated",
        conversation_id=payload.conversation_id,
    )
