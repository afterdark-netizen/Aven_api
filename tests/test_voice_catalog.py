from app.voice_catalog import get_voice_catalog


def test_voice_catalog_exposes_ten_design_profiles():
    catalog = get_voice_catalog()
    assert catalog["catalog_status"] == "design_preview"
    assert catalog["audio_available"] is False
    assert len(catalog["voices"]) == 10


def test_voice_catalog_has_both_voice_presentations_and_multiple_accents():
    catalog = get_voice_catalog()
    presentations = {voice["gender_presentation"] for voice in catalog["voices"]}
    accents = {accent["id"] for accent in catalog["accents"]}
    assert presentations == {"masculine", "feminine"}
    assert {"nigerian_english", "british_english", "american_english", "international_english"} <= accents
    assert all(voice["audio_available"] is False for voice in catalog["voices"])
