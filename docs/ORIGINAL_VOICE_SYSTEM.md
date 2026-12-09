# AVEN Original Voice System

## Product direction

AVEN's original voice collection blends natural, conversational realism with a restrained futuristic character. The catalogue supports multiple accent directions: Nigerian English, British English, American English, and International English.

The first collection contains ten designed identities:

| Voice | Presentation | Character |
| --- | --- | --- |
| Atlas | Masculine | Deep, confident, composed |
| Noah | Masculine | Warm, friendly, reassuring |
| Rex | Masculine | Mature, rich, authoritative |
| Kai | Masculine | Young, energetic, upbeat |
| Elias | Masculine | Smooth, professional, thoughtful |
| Luna | Feminine | Soft, soothing, thoughtful |
| Aria | Feminine | Bright, friendly, expressive |
| Nyra | Feminine | Deep, confident, poised |
| Elena | Feminine | Warm, gentle, reassuring |
| Zara | Feminine | Energetic, playful, bold |

These are original fictional voice identities, not copies of real people. Accent availability is a target for testing, not a guarantee that every voice/accent combination has been generated or validated.

## Current milestone

- `GET /v1/voices` returns the provider-neutral voice catalogue.
- Every entry is explicitly marked as a designed profile.
- Audio generation is not enabled yet. The API returns `audio_available: false` until a synthesis provider and approved voice assets are configured.
- Existing browser/device speech remains a fallback and is not represented as an AVEN original voice.

## Production architecture

1. **Voice catalogue:** stable AVEN voice IDs and descriptive metadata.
2. **Provider adapter:** a server-side interface for voice design, synthesis, streaming, and provider health. Provider credentials stay in private hosting environment variables.
3. **Voice asset registry:** store approved provider voice IDs, accent/language capabilities, model versions, consent/licensing records, and quality-review status.
4. **Speech endpoint:** authenticated `POST /v1/audio/speech` accepts text, voice ID, accent, and output format. Validate text length, access tier, and usage limits before calling a provider.
5. **Audio delivery:** stream or return generated audio; never expose provider API keys to the browser.
6. **Controls:** user-selectable voice, accent, playback speed, auto-speak, captions/transcript, stop playback, and opt-out.
7. **Cost controls:** character/audio quotas, caching where appropriate, per-plan limits, provider spend alerts, and abuse protection.

## Provider evaluation

No provider is locked in yet. Shortlist:

- **ElevenLabs:** promising for expressive speech and prompt-based voice design. Validate Nigerian English quality, commercial terms for the selected plan, data handling, latency, and actual cost before choosing it. Its current documentation describes multilingual synthesis and voice design. See https://elevenlabs.io/docs/overview/capabilities/text-to-speech and https://join.elevenlabs.io/api/voice-design.
- **Google Cloud Text-to-Speech:** broad language/locale coverage and brand-voice options; test the exact custom-voice eligibility and Nigerian accent fit. See https://cloud.google.com/text-to-speech.
- **Azure AI Speech:** enterprise custom voice options with an approval process and detailed speech controls; assess onboarding and operating costs. See https://learn.microsoft.com/azure/ai-services/speech-service/text-to-speech.

The decision must be based on listening tests using the same short script across voices and accents, plus written confirmation of commercial rights, voice ownership/portability, data retention, and pricing. Do not choose a provider from marketing claims alone.

## Safety, consent, and licensing

- Use synthetic voice designs or properly licensed voice talent.
- Never clone or imitate a real person's voice without their explicit, documented consent and the provider's required verification.
- Keep voice talent agreements, usage scope, territory, duration, and revocation terms with the asset record.
- Disclose that generated speech is AI-generated where appropriate.
- Do not send user microphone recordings to a synthesis provider unless the user explicitly chooses a feature that requires it and receives a clear explanation.

## Rollout

- **Phase 1:** catalogue and design profiles (current).
- **Phase 2:** provider bake-off and approved voice generation.
- **Phase 3:** backend synthesis endpoint and secure audio playback.
- **Phase 4:** accent QA, latency/cost tuning, accessibility, and user controls.
- **Phase 5:** optional premium voice packs, while keeping a useful baseline voice experience available to free users.
