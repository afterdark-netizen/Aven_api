# Gemini setup for AVEN

AVEN calls Gemini from its FastAPI backend. The API key must never be placed in the browser, frontend repository, or a public commit.

## Model

The default model is `gemini-3.5-flash-lite`, selected as a cost-sensitive model for everyday chat. You can change it with the `GEMINI_MODEL` environment variable. Check the model's current availability and quota in Google AI Studio before relying on it.

## Create an API key

1. Open [Google AI Studio API keys](https://aistudio.google.com/app/apikey).
2. Create an API key for a project eligible to use the Gemini API.
3. Keep the key private. Do not paste it into this repository or the AVEN web app.

Google's free tier has model- and project-specific eligibility, quotas, and rate limits. Free access is not guaranteed for every account or project. Do not enable billing for this AVEN setup unless you deliberately decide to change the zero-cost requirement.

## Configure local development

Create a local `.env` file (never commit it) and set:

```dotenv
GEMINI_API_KEY=your_private_key
GEMINI_MODEL=gemini-3.5-flash-lite
```

Load those values into your local process before starting FastAPI. The current backend reads environment variables directly.

## Configure the hosted API

In the Railway service's Variables settings, add:

- `GEMINI_API_KEY`: the private key from Google AI Studio.
- `GEMINI_MODEL`: `gemini-3.5-flash-lite` (optional; this is the code default).

Then redeploy or restart the service. The frontend continues to call AVEN's own `/v1/chat` endpoint. It never receives the Gemini key.

## Verify

1. Open `/health` on the deployed API.
2. Open `/v1/models` and confirm `assistant_provider` is `gemini`.
3. Send a short test message from the AVEN interface.
4. If Gemini returns a quota or access error, inspect the project's AI Studio usage and rate-limit dashboard. Do not switch on billing just to clear an error.

## Chat context

The web client sends the last 12 successful conversation turns to AVEN. The backend validates the history and passes it to Gemini as a multi-turn prompt. Cloud conversation storage remains a separate account feature.
