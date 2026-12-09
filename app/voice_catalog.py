"""Provider-neutral catalogue for AVEN's original voice identities.

These are designed voice profiles, not generated audio assets. A synthesis provider
must be configured before any profile can produce speech.
"""

ACCENTS = [
    {"id": "nigerian_english", "label": "Nigerian English", "status": "planned"},
    {"id": "british_english", "label": "British English", "status": "planned"},
    {"id": "american_english", "label": "American English", "status": "planned"},
    {"id": "international_english", "label": "International English", "status": "planned"},
]

VOICE_PROFILES = [
    {"id": "atlas", "name": "Atlas", "gender_presentation": "masculine", "personality": "Deep, confident, composed", "signature": "Grounded low register with a subtle cinematic edge"},
    {"id": "noah", "name": "Noah", "gender_presentation": "masculine", "personality": "Warm, friendly, reassuring", "signature": "Natural conversational warmth and gentle pacing"},
    {"id": "rex", "name": "Rex", "gender_presentation": "masculine", "personality": "Mature, rich, authoritative", "signature": "Full-bodied resonance with measured delivery"},
    {"id": "kai", "name": "Kai", "gender_presentation": "masculine", "personality": "Young, energetic, upbeat", "signature": "Bright articulation and lively rhythm"},
    {"id": "elias", "name": "Elias", "gender_presentation": "masculine", "personality": "Smooth, professional, thoughtful", "signature": "Clear diction and calm studio polish"},
    {"id": "luna", "name": "Luna", "gender_presentation": "feminine", "personality": "Soft, soothing, thoughtful", "signature": "Airy warmth with a quiet futuristic sheen"},
    {"id": "aria", "name": "Aria", "gender_presentation": "feminine", "personality": "Bright, friendly, expressive", "signature": "Open, upbeat delivery with natural inflection"},
    {"id": "nyra", "name": "Nyra", "gender_presentation": "feminine", "personality": "Deep, confident, poised", "signature": "Velvety lower register and cinematic presence"},
    {"id": "elena", "name": "Elena", "gender_presentation": "feminine", "personality": "Warm, gentle, reassuring", "signature": "Soft conversational tone and patient pacing"},
    {"id": "zara", "name": "Zara", "gender_presentation": "feminine", "personality": "Energetic, playful, bold", "signature": "Expressive rhythm and crisp, lively delivery"},
]


def get_voice_catalog() -> dict:
    """Return the planned AVEN voice identities and current generation status."""
    return {
        "catalog_version": "0.1",
        "catalog_status": "design_preview",
        "audio_available": False,
        "quality_direction": "natural realism blended with a subtle futuristic character",
        "accent_direction": "multiple accents",
        "accents": ACCENTS,
        "voices": [
            {
                **voice,
                "status": "designed_profile",
                "available_accents": [accent["id"] for accent in ACCENTS],
                "audio_available": False,
            }
            for voice in VOICE_PROFILES
        ],
        "notice": "Voice identities are design profiles. No custom audio has been generated or connected yet.",
    }
