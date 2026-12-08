# AVEN API

The backend and original-model research foundation for AVEN.

## Run the API

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

Open port 8000 in the Codespaces Ports panel, then visit `/docs`.

## AVEN's original model

AVEN now has its own small character-level Transformer architecture in
`aven_engine/`. It is implemented with PyTorch and does not call an external
chat-completion API.

Install its optional dependency:

```bash
pip install -r requirements-model.txt
```

Prepare a UTF-8 plain-text training file containing material you have permission
to use, then train:

```bash
python -m aven_engine.train --data data/your_training_text.txt --steps 2000
```

The default checkpoint path is `models/aven-tiny.pt`. You can change it with
the `AVEN_MODEL_PATH` environment variable. Once a checkpoint exists, the API
loads the model on the first chat request.

**Important:** this is an educational first model, not a capable general-purpose
assistant yet. Character-level models trained on small datasets usually produce
weak or incoherent text. Better tokenization, larger curated datasets, evaluation,
safety training and substantial compute will be needed for later generations.
Do not put private, confidential or copyrighted training material in the repo.
Model checkpoints and local text datasets are excluded by `.gitignore`.

## Endpoints

- `GET /` API information
- `GET /health` health check
- `GET /v1/models` AVEN model status
- `POST /v1/chat` text generation when a trained checkpoint is available
- `GET /docs` interactive API documentation

## Development and production

The API is not production-ready. Before public launch, add authentication,
rate limits, usage controls, logging, monitoring, abuse prevention and a
production secret-management system. Configure `AVEN_ALLOWED_ORIGINS` with
the exact frontend origins. Never commit secrets.
