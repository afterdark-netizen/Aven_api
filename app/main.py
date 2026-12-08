from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

app = FastAPI(
    title="AVEN API",
    description="The backend foundation for AVEN, your intelligent workspace.",
    version="0.1.0",
)

# Development default. Before production, replace "*" with trusted frontend origins.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=8000)


class ChatResponse(BaseModel):
    assistant: str
    status: str


@app.get("/")
def root():
    return {
        "name": "AVEN API",
        "version": "0.1.0",
        "message": "Welcome to AVEN.",
        "docs": "/docs",
        "health": "/health",
    }


@app.get("/health")
def health():
    return {"status": "ok", "service": "aven-api"}


@app.post("/v1/chat", response_model=ChatResponse)
def chat(payload: ChatRequest):
    # The model is not connected yet. Never return fabricated AI answers.
    raise HTTPException(
        status_code=501,
        detail=(
            "AVEN chat is not connected to an AI model yet. "
            "The API route is ready for the next development stage."
        ),
    )
