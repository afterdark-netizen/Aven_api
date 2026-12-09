import os
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from aven_engine.tools import calculate as calculate_expression, convert_units
from app.auth import initialize_database, router as auth_router
from app.conversations import router as conversations_router
from app.voice_catalog import get_voice_catalog

APP_VERSION = "0.4.0"
MODEL_PATH = Path(os.getenv("AVEN_MODEL_PATH", "models/aven-tiny.pt"))
_runtime = None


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


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=8000)
    conversation_id: str | None = Field(default=None, max_length=128)


class ChatResponse(BaseModel):
    assistant: str
    status: str
    conversation_id: str | None = None


class CalculateRequest(BaseModel):
    expression: str = Field(min_length=1, max_length=200)


class ConvertRequest(BaseModel):
    value: float
    from_unit: str = Field(min_length=1, max_length=32)
    to_unit: str = Field(min_length=1, max_length=32)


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


@app.post("/v1/chat", response_model=ChatResponse)
def chat(payload: ChatRequest):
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
