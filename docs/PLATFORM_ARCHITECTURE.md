# AVEN Platform Architecture

**Status:** Product direction approved; architecture baseline  
**Product vision:** An all-in-one AI platform for conversations, research, productivity, documents, voice, images, and video.

## 1. Product principles

1. AVEN owns its product experience, accounts, API, orchestration, user settings, conversation records, subscriptions, and entitlement decisions.
2. Specialist providers may be connected behind AVEN-owned interfaces for capabilities that are expensive or impractical to train immediately (speech, image generation, video generation, and selected model inference).
3. Provider integrations must be replaceable. Provider-specific code must not leak into frontend code or public API contracts.
4. Never advertise a feature as available until its end-to-end flow has passed tests.
5. Protect user files and conversations with authentication, per-user authorization, retention controls, and private storage.
6. Keep secrets in hosting environment variables or a secrets manager. Never commit them.

## 2. Platform map

```text
AVEN Web / Installable PWA / Future Android app
                    |
              AVEN Public API
                    |
     Authentication + Rate Limits + Entitlements
                    |
             Assistant Orchestrator
       /       |       |       |       \
    Chat    Search   Tools   Files    Media
      |       |       |       |        |
   Model   Search   Calc/   Extract   Voice / Image /
  Runtime  Provider Convert  + Store   Video Providers
      \       |       |       |        /
             Result Composer
                    |
     PostgreSQL + Private Object Storage
                    |
        Usage Metering + Billing Webhooks
```

### Main layers

- **Clients:** responsive web app/PWA first; Android app or wrapper later.
- **API:** FastAPI routes, request validation, authentication, rate limits, and versioned contracts.
- **Identity:** AVEN-owned accounts, secure password hashing, access/refresh token lifecycle, recovery and verification.
- **Orchestrator:** interprets a user request, selects an allowed capability, checks plan limits, invokes tools/providers, and returns a unified response.
- **Model runtime:** AVEN's own model development and inference, with explicit capability and quality boundaries.
- **Tools:** calculator, unit conversion, currency data, web research, reminders, and future integrations.
- **Files:** secure upload, file-type validation, malware scanning where available, extraction, analysis, export, and deletion.
- **Media:** provider-neutral interfaces for speech recognition, speech synthesis, image generation/editing, and video generation.
- **Data:** PostgreSQL for structured records; private object storage for uploads and generated assets.
- **Commercial layer:** plans, trials, checkout, verified webhooks, server-side entitlements, invoices/receipts, usage metering, and cancellation.

## 3. Capability modules

| Module | First useful release | Later expansion |
| --- | --- | --- |
| Assistant chat | authenticated chat API and useful responses | richer orchestration, context and tool use |
| AVEN model | evaluated model runtime and honest status reporting | improved tokenizer, datasets, evaluation and scale |
| Research | search adapter and source-aware summaries | deeper research workflows |
| Productivity | calculator, unit conversion, reminders | calendar and task integrations |
| Files | PDF, DOCX, TXT and CSV upload/analysis | spreadsheets, presentations, exports and more formats |
| Voice | device speech support with clear limitations | AVEN voice service and ten designed voice identities |
| Images | provider adapter, generation jobs and saved outputs | editing, variations and style controls |
| Video | queued generation jobs and status tracking | image-to-video, editing and longer workflows |
| Memory | user-controlled preferences and conversation context | searchable long-term memory with controls |
| Integrations | narrow, permissioned tool interface | plugin directory and connected apps |

## 4. Suggested backend package boundaries

Keep the current FastAPI application working while gradually introducing these modules:

- `app/auth/`: registration, login, token lifecycle, verification and recovery.
- `app/conversations/`: conversations, messages, ownership checks and history.
- `app/orchestrator/`: intent routing, tool selection and response composition.
- `app/tools/`: calculator, converters, search and productivity tools.
- `app/files/`: upload validation, object storage, extraction and file analysis.
- `app/media/`: provider interfaces and job records for voice, image and video.
- `app/billing/`: plans, subscriptions, trials, payment adapters, webhook verification and entitlements.
- `app/usage/`: quotas, metering and abuse controls.
- `app/core/`: settings, database, logging, security and shared dependencies.

These are target boundaries, not a requirement to move every existing file at once. Refactor incrementally with tests.

## 5. Initial data model

Use database migrations and enforce ownership in every query.

- **users:** id, normalized_email, password_hash, status, created_at, updated_at.
- **refresh_sessions:** id, user_id, hashed_token, expires_at, revoked_at, device_label.
- **conversations:** id, user_id, title, created_at, updated_at, archived_at.
- **messages:** id, conversation_id, user_id, role, content, status, created_at.
- **user_preferences:** user_id, preference_key, preference_value, updated_at.
- **files:** id, user_id, storage_key, original_name, mime_type, size_bytes, scan_status, processing_status, created_at, deleted_at.
- **media_jobs:** id, user_id, kind, provider, status, input_metadata, output_storage_key, error_code, created_at, completed_at.
- **plans:** id, code, display_name, active.
- **subscriptions:** id, user_id, plan_id, interval, status, trial_started_at, trial_ends_at, current_period_start, current_period_end, cancel_at_period_end.
- **payments:** id, user_id, provider, provider_reference, amount_minor, currency, status, created_at.
- **usage_events:** id, user_id, capability, quantity, unit, created_at.

Do not store raw payment credentials or unneeded sensitive content. Store provider references and only the metadata required to operate the service.

## 6. API shape

Keep existing routes compatible while adding authenticated, versioned endpoints.

| Area | Proposed routes |
| --- | --- |
| Health and models | `GET /health`, `GET /v1/models` |
| Auth | existing `/v1/auth/*`; later refresh, logout, verify and recovery |
| Chat | `POST /v1/chat`, `GET/POST /v1/conversations`, `GET/DELETE /v1/conversations/{id}` |
| Tools | existing `/v1/tools/calculate`, `/v1/tools/convert`; later search and productivity tools |
| Files | `POST /v1/files`, `GET /v1/files/{id}`, `DELETE /v1/files/{id}`, `POST /v1/files/{id}/analyze` |
| Voice | `GET /v1/voices`, `POST /v1/voice/speech`, `POST /v1/voice/transcriptions` |
| Media | `POST /v1/media/images`, `POST /v1/media/videos`, `GET /v1/media/jobs/{id}` |
| Billing | `GET /v1/billing/plans`, `POST /v1/billing/checkout`, `GET /v1/billing/subscription`, `POST /v1/billing/cancel` |
| Usage | `GET /v1/usage` |

All user data routes require authentication and ownership checks. Provider webhooks use separate signature verification and idempotency handling.

## 7. Plans and monetization

The current proposed prices remain planning values, not live offers:

- Free: ₦0 with fair-use limits.
- Plus: ₦3,000/month proposed.
- Pro: ₦7,000/month proposed.
- Business: ₦15,000/month proposed.

Support monthly and yearly billing. The planned Pro trial is 14 days for eligible new users. Before activation, clearly disclose trial duration, renewal choice, price, billing date, and cancellation. Do not charge without valid authorization. Do not activate paid access based only on frontend state. Verify payment webhooks and enforce entitlements on the server.

Start with one suitable payment provider for the first supported market after business onboarding and settlement details are ready. Keep payment integration behind an adapter so another provider can be added later.

## 8. Security and reliability requirements

- HTTPS everywhere in deployed environments.
- Strong password hashing; secure access/refresh token rotation and revocation.
- Rate limits for login, registration, chat, uploads and expensive media jobs.
- Strict file size/type limits; generated storage keys; private buckets; short-lived download links.
- Per-user authorization for every conversation, file, job, billing and usage record.
- Provider timeouts, retries with limits, idempotency keys and clear failure states.
- Payment webhook signature verification and replay protection.
- Structured logs with secrets and sensitive user content redacted.
- Database migrations, backups, restore tests and retention/deletion policies.
- User controls for memory, conversation history, uploaded files and account deletion.
- Safety checks for high-risk requests and abuse monitoring.
- Usage budgets and quotas to prevent unexpected provider bills.

## 9. Delivery sequence

### Milestone 0: baseline and production readiness
- Verify current API, frontend, tests and deployment.
- Configure PostgreSQL and private secrets.
- Add database migrations, structured settings and health/readiness checks.
- Add rate limiting, error handling and basic monitoring.

### Milestone 1: usable assistant
- Complete sign-up/login UI and secure token handling.
- Add cloud conversations and messages scoped to the signed-in user.
- Add a useful assistant orchestration layer.
- Evaluate AVEN model quality; show an honest unavailable/limited state where needed.

### Milestone 2: early paid beta
- Add usage metering and server-side plan entitlements.
- Complete checkout, verified webhooks, trial lifecycle and cancellation.
- Recruit a small beta cohort and measure retention, latency and cost per active user.

### Milestone 3: documents and research
- Secure file uploads, extraction and analysis.
- Web research adapter with source attribution.
- Export generated summaries and reports.

### Milestone 4: voice and image studio
- Provider-neutral speech and image adapters.
- Test Nigerian English and the other planned accents before claiming voice quality.
- Generate and store media asynchronously with user-visible job status.

### Milestone 5: video and integrations
- Add queued video generation only after unit economics and provider limits are understood.
- Add permissioned integrations and a controlled tool directory.

## 10. Definition of done for public launch

AVEN is ready for a public paid launch only when:

- Users can register, sign in, recover access and securely sign out.
- Chat and file records are private to their owners.
- Core advertised features pass automated and manual end-to-end tests.
- Billing, trial expiry, cancellation, refunds and webhook retries are tested.
- Limits prevent runaway usage and unexpected costs.
- Privacy, terms, support and deletion processes are published.
- Backups, monitoring and incident response are in place.
- The product clearly distinguishes live features from planned features.

## 11. Current verified baseline (repository inspection)

At the time this architecture was added:

- FastAPI backend and browser frontend exist.
- Auth routes use Argon2 password hashing and signed access tokens; deployment still needs configured database and secret.
- Chat route requires AVEN's own model checkpoint; without it the route returns `503 MODEL_NOT_CONFIGURED`.
- Chat history is currently browser-local, not cloud-persisted or account-scoped.
- Calculator and unit-conversion endpoints exist.
- `GET /v1/voices` returns ten designed profiles; custom AVEN audio is not yet generated or connected.
- The billing screen is a proposal UI only; checkout, trials, payments and entitlements are not live.
- File upload, image generation and video generation are not yet implemented.

This baseline must be rechecked against the repository and deployed service as implementation progresses.
