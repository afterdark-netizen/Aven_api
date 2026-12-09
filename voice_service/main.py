"""Private AVEN neural voice service powered by Qwen3-TTS.

Run on a GPU host. The main AVEN API should call this service server-to-server.
"""
from __future__ import annotations

import io
import os
import threading
from typing import Literal

import soundfile as sf
import torch
from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, Field

MODEL_ID = os.getenv("QWEN_TTS_MODEL", "Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign")
VOICE_TOKEN = os.getenv("VOICE_SERVICE_TOKEN", "")
DEVICE = os.getenv("VOICE_DEVICE", "cuda:0")
_requested_dtype = os.getenv("VOICE_DTYPE", "auto").lower()
_dtype_options = {
    "float16": torch.float16,
    "fp16": torch.float16,
    "bfloat16": torch.bfloat16,
    "bf16": torch.bfloat16,
    "float32": torch.float32,
    "fp32": torch.float32,
}
if _requested_dtype == "auto":
    if DEVICE.startswith("cuda") and torch.cuda.is_available():
        MODEL_DTYPE = torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16
    else:
        MODEL_DTYPE = torch.float32
elif _requested_dtype in _dtype_options:
    MODEL_DTYPE = _dtype_options[_requested_dtype]
else:
    raise ValueError("VOICE_DTYPE must be auto, float16, bfloat16, or float32.")
_model = None
_model_lock = threading.Lock()
_generation_lock = threading.Lock()

app = FastAPI(
    title="AVEN Voice Engine",
    description="Private neural speech service powered by Qwen3-TTS.",
    version="0.1.0",
)

VOICE_DESIGNS = {
    "aura": (
        "A distinctive adult female English voice. Warm, clear, composed and "
        "friendly, with natural conversational rhythm, precise pronunciation, "
        "gentle expressiveness and a medium pitch. Avoid exaggerated sweetness."
    ),
    "orion": (
        "A distinctive adult male English voice. Calm, confident, articulate "
        "and approachable, with natural conversational rhythm, precise "
        "pronunciation, a smooth medium-low pitch and restrained expressiveness."
    ),
}


class SpeechRequest(BaseModel):
    text: str = Field(min_length=1, max_length=1800)
    voice: Literal["aura", "orion"] = "aura"
    language: Literal["English"] = "English"
    style: str | None = Field(default=None, max_length=160)


def load_model():
    global _model
    if _model is not None:
        return _model
    with _model_lock:
        if _model is None:
            if not torch.cuda.is_available() and DEVICE.startswith("cuda"):
                raise RuntimeError("A CUDA GPU is required. Deploy this service on a GPU host.")
            from qwen_tts import Qwen3TTSModel

            _model = Qwen3TTSModel.from_pretrained(
                MODEL_ID,
                device_map=DEVICE,
                dtype=MODEL_DTYPE,
            )
    return _model


def require_service_token(authorization: str | None):
    if not VOICE_TOKEN:
        raise HTTPException(status_code=503, detail="Voice service is not configured.")
    expected = f"Bearer {VOICE_TOKEN}"
    if authorization is None or not __import__("hmac").compare_digest(authorization, expected):
        raise HTTPException(status_code=401, detail="Unauthorized voice service request.")


@app.get("/health")
def health():
    return {
        "status": "ok",
        "service": "aven-voice",
        "provider": "Qwen3-TTS",
        "model": MODEL_ID,
        "gpu_available": torch.cuda.is_available(),
        "dtype": str(MODEL_DTYPE).replace("torch.", ""),
        "model_loaded": _model is not None,
    }


@app.post("/v1/speech")
def generate_speech(
    payload: SpeechRequest,
    authorization: str | None = Header(default=None),
):
    require_service_token(authorization)
    try:
        model = load_model()
        instruction = VOICE_DESIGNS[payload.voice]
        if payload.style:
            instruction = f"{instruction} Additional delivery direction: {payload.style}"
        # Serialize GPU inference until the serving layer gains a managed queue.
        with _generation_lock:
            wavs, sample_rate = model.generate_voice_design(
                text=payload.text,
                language=payload.language,
                instruct=instruction,
            )
        audio = io.BytesIO()
        sf.write(audio, wavs[0], sample_rate, format="WAV", subtype="PCM_16")
        return Response(
            content=audio.getvalue(),
            media_type="audio/wav",
            headers={"Cache-Control": "no-store", "X-AVEN-Voice": payload.voice},
        )
    except HTTPException:
        raise
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=f"Voice engine unavailable: {exc}") from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail="Speech generation failed.") from exc
