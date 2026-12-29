# AVEN

AVEN is an independent AI assistant project. This repository contains its FastAPI backend, original-model research code, authentication foundation, and web interface.

> **Current stage:** AVEN is an early MVP under active development, not a production-ready service. The chat endpoint generates replies only when AVEN's own trained model checkpoint is available. Account authentication requires a configured database and signing secret.

## Product architecture

The approved all-in-one product direction, platform layers, API boundaries, data model, security requirements, monetization design, and delivery milestones are documented in [AVEN Platform Architecture](docs/PLATFORM_ARCHITECTURE.md).

## Project components

- **Web interface:** responsive browser interface in `web/`, deployed separately through GitHub Pages.
- **Backend API:** Python and FastAPI in `app/`.
- **Authentication:** AVEN-owned email/password registration and login using Argon2 password hashing and signed JWT access tokens.
- **Original model research:** a small character-level Transformer implemented with PyTorch in `aven_engine/`.
- **Tests:** API and authentication tests in `tests/`.

## Run the API locally

Python 3.12 is recommended.

```bash
python -m venv .venv

# macOS / Linux
source .venv/bin/activate

# Windows PowerShell
# .venv\Scripts\Activate.ps1

python -m pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

Open [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs) for interactive API documentation, or [http://127.0.0.1:8000/health](http://127.0.0.1:8000/health) for the health check.

The API can start without account storage configured. Registration and login will return a configuration error until the required database and secret are supplied.

## Configuration

Copy `.env.example` to `.env` and configure your environment. Never commit `.env`, database credentials, signing secrets, or other private values.

| Variable | Purpose |
| --- | --- |
| `AVEN_ALLOWED_ORIGINS` | Comma-separated list of exact frontend origins allowed by CORS. |
| `DATABASE_URL` | PostgreSQL connection string for account storage. |
| `AVEN_AUTH_SECRET` | Private random secret of at least 32 characters used to sign access tokens. |
| `AVEN_MODEL_PATH` | Optional model checkpoint path. Defaults to `models/aven-tiny.pt`. |
| `GEMINI_API_KEY` | Optional server-side Gemini API key. When set, Gemini powers chat and can automatically call AVEN tools. |
| `GEMINI_MODEL` | Optional Gemini model ID. Defaults to `gemini-3.8-flash`. |

Generate a signing secret locally:

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Keep this value private. Set it in your hosting provider's environment settings, not in source code or chat messages.

## Authentication API

AVEN has its own authentication routes in `app/auth.py`. It does not depend on Firebase, Auth0, or a hosted third-party login API.

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `POST` | `/v1/auth/register` | Create an account and return an access token. |
| `POST` | `/v1/auth/login` | Verify credentials and return an access token. |
| `GET` | `/v1/auth/me` | Return the signed-in user's account details. |

Registration and login accept JSON:

```json
{
  "email": "you@example.com",
  "password": "a-password-at-least-12-characters"
}
```

Registration requires a password between 12 and 128 characters. Email addresses are normalized to lowercase. Passwords are hashed with Argon2; plaintext passwords are not stored. Successful registration and login return a bearer access token that expires after 30 minutes.

For the current-user endpoint, send the token in this header:

```http
Authorization: Bearer YOUR_ACCESS_TOKEN
```

Account endpoints require both a working `DATABASE_URL` and an `AVEN_AUTH_SECRET` of at least 32 characters. The initial implementation does not yet include refresh tokens, email verification, password reset, account recovery, or token revocation.

## Chat API and model status

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `GET` | `/v1/models` | Report AVEN's model checkpoint status. |
| `GET` | `/v1/voices` | Return AVEN's original voice design catalogue and audio-generation status. |
| `POST` | `/v1/chat` | Generate a reply with Gemini when configured, otherwise use AVEN's local model checkpoint. |

Example chat request:

```json
{
  "message": "Help me plan my week.",
  "conversation_id": "optional-client-conversation-id"
}
```

The chat endpoint accepts a message and optional client conversation ID. When `GEMINI_API_KEY` is configured on the backend, Gemini handles the response and can automatically invoke AVEN's allow-listed calculator, unit converter, and currency converter. The interface does not need tool buttons. If Gemini is not configured, the API falls back to AVEN's own local model checkpoint and returns `503 MODEL_NOT_CONFIGURED` if that checkpoint is missing. Chat history is still browser-local and is not yet supplied as model conversation context.

## AVEN's original model

AVEN includes an early character-level decoder-only Transformer in `aven_engine/`. This is original model code and does not call an external chat-completion API.

Install the optional PyTorch dependency:

```bash
python -m pip install -r requirements-model.txt
```

Prepare a UTF-8 plain-text training file using material you have permission to use, then run:

```bash
python -m aven_engine.train --data data/aven_seed.txt --steps 2000
```

The default checkpoint is `models/aven-tiny.pt`. Set `AVEN_MODEL_PATH` to use a different location. The API attempts to load the checkpoint when the first chat request arrives.

**Model limitation:** this is an educational first model, not yet a capable general-purpose assistant. A small character-level model trained on a small dataset will usually produce limited or incoherent text. Stronger generations will require better tokenization, larger carefully curated datasets, evaluation, safety work, and significantly more compute. Do not add private, confidential, or copyrighted training material without permission. Local datasets and model checkpoints are excluded by `.gitignore`.

## Run the tests

```bash
python -m pip install -r requirements.txt
pytest
```

GitHub Actions runs the repository's automated test workflow when changes are pushed.

## Deployment

The frontend and backend are deployed separately:

- **Web interface:** [AVEN on GitHub Pages](https://afterdark-netizen.github.io/Aven_api/)
- **Backend:** the FastAPI service can be deployed as a web service using the included `render.yaml`.

For a backend deployment, configure these private environment variables in the hosting provider:

- `DATABASE_URL`: a PostgreSQL database connection string.
- `AVEN_AUTH_SECRET`: a randomly generated secret of at least 32 characters.
- `AVEN_ALLOWED_ORIGINS`: the exact deployed frontend origin, for example `https://afterdark-netizen.github.io`.
- `GEMINI_API_KEY`: optional Gemini API key, stored only in the backend hosting environment. Use Google AI Studio free-tier access if available and do not enable billing for this $0 setup.
- `GEMINI_MODEL`: optional model override; defaults to `gemini-3.8-flash`.

The included Render configuration specifies the free web-service plan where available. Provider plans, availability, and limits can change. A deployed health endpoint only confirms that the API process is responding; it does not confirm that account storage or the AI model is configured.

After the backend is deployed, set its base URL in the web interface's API settings.

## Subscription product plan

AVEN will support both **monthly and yearly billing**.

### Plans (proposed pricing)

| Plan | Proposed price | Intended access |
| --- | ---: | --- |
| Free | ₦0 | Core features with fair-use limits. |
| Plus | ₦3,000/month | Expanded usage and features. |
| Pro | ₦7,000/month | Premium assistant experience and higher limits. |
| Business | ₦15,000/month | Team and business-oriented capabilities. |

These are planning prices, not published offers. Yearly prices and discounts will be defined before launch.

### Pro trial

- New eligible users receive a **14-day free Pro trial**.
- The trial grants Pro entitlements for the full trial period.
- Before a trial starts, the interface must clearly show its duration, what happens when it ends, the renewal price, and how to cancel.
- Do not charge a user without valid authorization and clear disclosure. Whether a payment method is required to start the trial is a launch decision still to be finalized.
- At the end of the trial, access should follow the user's clearly disclosed choice and the applicable payment-provider rules. No surprise charge.

### Implementation requirements

- Support monthly and yearly subscription intervals.
- Integrate a payment provider such as Paystack or Flutterwave after the business account is ready.
- Create server-side subscription records and enforce plan entitlements on the API. Never unlock paid features based only on frontend state.
- Verify payment-provider webhooks and signatures before activating, renewing, changing, or cancelling entitlements.
- Handle failed payments, cancellations, refunds, trial expiry, and subscription status changes.
- Provide users with a clear plan, billing, and cancellation view.
- Keep payment secrets in private hosting environment variables. Never commit keys to Git or paste them into chat.

## Subscription centre interface

The web interface now includes an initial Plans & Billing screen with:
- Free, Plus, Pro, and Business plan cards.
- A working monthly/yearly display switch.
- The proposed 14-day Pro trial information.
- Clear messaging that prices are proposals and yearly prices are not yet set.
- Explicit notices that checkout and trial activation are not live and this screen does not collect payments.

This is a frontend milestone only. It does not create subscriptions, start trials, process payments, or grant premium entitlements. Those require authenticated accounts, database-backed subscription records, payment-provider integration, verified webhooks, and server-side entitlement checks.

## Voice Studio (Phase 1 browser MVP)

The web interface includes an initial browser-based Voice Studio in `web/voice-studio.js`.

- Speech input uses the browser Speech Recognition API when supported and permitted.
- Speech output uses the device/browser Speech Synthesis voices.
- Users can choose a male/female voice style where the browser exposes identifiable voice metadata, select an available device voice, adjust rate and pitch, and optionally enable spoken assistant replies.
- Voice preferences are stored locally in that browser.

**Important limitations:** voice availability and recognition support vary by browser, operating system, language, and installed speech services. The male/female filters are best-effort labels based on voice metadata, not guarantees. These are device-provided voices, not custom AVEN voices or voice cloning. No audio is uploaded to AVEN's backend by this feature. A production voice service will need a provider abstraction, accessibility testing, privacy controls, consent safeguards, and an explicit review of licensing and operating costs.

## Current development roadmap

1. Complete and verify the backend authentication foundation.
2. Deploy the API and configure PostgreSQL and private environment variables.
3. Add sign-up and login screens to the web interface.
4. Implement authenticated cloud conversation history with per-user access controls.
5. Connect and evaluate AVEN's own model runtime.
6. Add production protections such as rate limiting, usage controls, monitoring, abuse prevention, database migrations, password recovery, and a secure token lifecycle.
7. Build subscription plans, the 14-day Pro trial, monthly/yearly checkout, verified payment webhooks, and server-enforced entitlements.
8. Make the web app installable as a PWA, then evaluate an Android APK wrapper.

## Security

- Never commit real secrets, passwords, database URLs, or private training data.
- Use HTTPS for deployed services.
- Restrict CORS to trusted frontend origins.
- Keep account and conversation data scoped to the authenticated user when cloud history is introduced.
- Review authentication, rate limiting, logging, monitoring, backups, and recovery before opening the service to public use.

AVEN is being built step by step: its own interface, backend, account system, and eventually its own increasingly capable model.


## Accounts and cloud conversations

AVEN now includes authenticated conversation-storage endpoints:

- `GET /v1/conversations` — list the signed-in user's conversations.
- `POST /v1/conversations` — create a conversation.
- `GET /v1/conversations/{conversation_id}` — retrieve a conversation and its messages.
- `POST /v1/conversations/{conversation_id}/messages` — save a user or assistant message.
- `DELETE /v1/conversations/{conversation_id}` — delete a conversation.

All conversation endpoints require a Bearer access token issued by `/v1/auth/register` or `/v1/auth/login`. A user can only access their own conversations.

### Required Railway configuration

Before account registration and cloud history can work in production, configure:

- `DATABASE_URL`: a PostgreSQL connection string from the Railway database service.
- `AVEN_AUTH_SECRET`: a randomly generated secret of at least 32 characters. Keep it private and set it only as a Railway environment variable.
- `AVEN_ALLOWED_ORIGINS`: comma-separated trusted frontend origins. Include the deployed AVEN Pages origin.

The frontend keeps the short-lived access token in session storage. Users may need to sign in again after their browser session ends or their token expires. Token refresh and password recovery are not implemented yet.

Cloud conversation sync is best-effort: the browser keeps its local conversation copy if the API or database is temporarily unavailable. Do not treat the current authentication flow as a finished security audit or launch-ready identity system.


## Google sign-in

AVEN supports Google Identity Services for web sign-in. Create an OAuth 2.0 **Web application** client in Google Cloud Console and add the frontend origin (for the current GitHub Pages site: `https://afterdark-netizen.github.io`) to **Authorized JavaScript origins**. No redirect URI is needed for the Google Identity Services button flow.

Set `GOOGLE_CLIENT_ID` in the Railway API service variables to the generated client ID. The same value is served to the browser by `GET /v1/auth/google/config`; it is an OAuth client identifier, not a private API key. The backend verifies each Google ID token against that client ID before issuing an AVEN access token. Keep `GEMINI_API_KEY`, `DATABASE_URL`, and `AVEN_AUTH_SECRET` private in Railway.
