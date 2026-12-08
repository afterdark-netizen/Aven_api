# AVEN API · Starter 0.1

The backend foundation for AVEN, your intelligent workspace.

## Run in GitHub Codespaces

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

On Windows PowerShell, activate with:
`\.venv\Scripts\Activate.ps1`

Open port 8000 in the Codespaces Ports panel, then visit:
- `/` API welcome response
- `/health` health check
- `/docs` interactive API documentation

## Endpoints

- `GET /`
- `GET /health`
- `POST /v1/chat` (registered; returns HTTP 501 until an AI model is connected)
- `GET /docs`

## Before production

This is a development starter, not a production-ready public service.
Configure specific CORS origins, authentication, rate limits, logging, monitoring,
abuse controls and secure secret management. Never put provider keys in frontend
code or commit secrets to GitHub.
