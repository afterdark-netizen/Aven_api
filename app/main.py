import os
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

APP_VERSION = "0.2.0"


def get_allowed_origins() -> list[str]:
    """Read trusted frontend origins from the environment."""
    raw = os.getenv("AVEN_ALLOWED_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000")
    return [origin.strip() for origin in raw.split(",") if origin.strip()]


app = FastAPI(
    title="AVEN API",
    description="The backend foundation for AVEN, your intelligent workspace.",
    version=APP_VERSION,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=get_allowed_origins(),
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type", "Authorization"],
)


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=8000)
    conversation_id: str | None = Field(default=None, max_length=128)


class ChatResponse(BaseModel):
    assistant: str
    status: str
    conversation_id: str | None = None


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


@app.get("/v1/models")
def list_models():
    """Report the current model integration state without pretending a model exists."""
    return {
        "data": [
            {
                "id": "aven-foundation-model",
                "object": "model",
                "status": "not_configured",
                "ownership": "AVEN",
            }
        ]
    }


@app.post("/v1/chat", response_model=ChatResponse)
def chat(payload: ChatRequest):
    # The API contract is in place. The next stage connects AVEN's own model runtime.
    raise HTTPException(
        status_code=503,
        detail={
            "code": "MODEL_NOT_CONFIGURED",
            "message": (
                "AVEN's model runtime is not connected yet. "
                "The API is online, but chat generation is not available."
            ),
        },
    )
