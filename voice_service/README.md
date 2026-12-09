# AVEN Voice Engine

Private, GPU-hosted speech service for AVEN, powered by Qwen3-TTS VoiceDesign.

## Why this is a separate service

The existing Railway AVEN API is a lightweight FastAPI application. Qwen3-TTS is a large neural model and should run on a dedicated GPU host rather than being installed into the main API container. The main API will call this service privately using a bearer token.

## Model

Default model: `Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign`.

The model is loaded lazily on the first authenticated synthesis request. It uses CUDA and bfloat16 by default. Set `VOICE_DEVICE` only if the selected host has a compatible alternative device. GPU memory requirements depend on the model, precision, and serving configuration; validate on the actual GPU before production.

## Environment

- `VOICE_SERVICE_TOKEN`: required random secret shared only with the main AVEN API.
- `QWEN_TTS_MODEL`: optional Hugging Face model ID.
- `VOICE_DEVICE`: defaults to `cuda:0`.

Never commit the service token or model credentials.

## Run

Use Python 3.12 in a clean environment. Install a PyTorch build compatible with the host's NVIDIA CUDA runtime first, then:

```bash
pip install -r requirements.txt
uvicorn voice_service.main:app --host 0.0.0.0 --port 8080
```

The first generation downloads the model weights if they are not already cached. For production, pre-download/cache the model during image build or persistent-volume initialization to avoid a long first request.

## Endpoints

- `GET /health`: non-sensitive service and GPU status.
- `POST /v1/speech`: authenticated WAV synthesis.

Example request:

```http
POST /v1/speech
Authorization: Bearer <VOICE_SERVICE_TOKEN>
Content-Type: application/json

{"text":"Hello. I'm AVEN. How can I help you today?","voice":"aura"}
```

The response is a WAV audio file. Supported voice IDs are `aura` and `orion`.

## Voice identity and language notes

Aura and Orion are initial voice-design prompts, not separately trained or fine-tuned proprietary speakers yet. Qwen3-TTS VoiceDesign can create voices from natural-language descriptions. For a stable identity across sessions, the next stage should generate and approve reference samples, then evaluate a reusable voice-design/clone workflow with consent-cleared recordings where applicable.

The released Qwen3-TTS language list includes English, but does not explicitly guarantee Nigerian English. Nigerian pronunciation must be evaluated with a representative test set before advertising it as supported. Do not use recordings of a real person for cloning without their explicit permission.

## Security and production hardening

- Put this service behind private networking or an authenticated gateway.
- Keep `VOICE_SERVICE_TOKEN` only in the GPU host and Railway secret variables.
- Add per-user quotas, request timeouts, queueing, abuse controls, and usage metering before public launch.
- Do not expose this GPU service directly to browsers.
- Keep model and voice assets in persistent storage; generated audio should not be retained unless the user requests it.

## License

Qwen3-TTS source and released model artifacts are published under Apache-2.0 by the Qwen project. Retain upstream notices and re-check the exact model artifact and dependency licenses before commercial distribution.
