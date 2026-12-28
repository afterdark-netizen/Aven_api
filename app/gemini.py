"""Gemini-backed response generation for AVEN.

The provider key stays on the server. The browser only calls AVEN's API.
"""
import os
from urllib.parse import quote

import httpx


class GeminiError(Exception):
    def __init__(self, code: str, message: str, status_code: int = 502):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code


SYSTEM_INSTRUCTION = (
    "You are AVEN, a thoughtful, capable AI assistant inside an intelligent workspace. "
    "Be clear, useful, honest about uncertainty, and warm without being overly familiar. "
    "Help users reason, write, plan, learn, and solve problems. Never claim to have performed "
    "actions you have not performed. Format answers for readability."
)


def generate_reply(message: str, history: list[dict] | None = None) -> str:
    """Generate one assistant reply using Google's Gemini Developer API."""
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise GeminiError(
            "AI_PROVIDER_NOT_CONFIGURED",
            "AVEN's AI connection is not configured yet. Add GEMINI_API_KEY to the backend environment.",
            503,
        )

    model = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip()
    if not model or len(model) > 100:
        raise GeminiError("AI_MODEL_CONFIGURATION_INVALID", "AVEN's Gemini model setting is invalid.", 503)

    contents = []
    for item in (history or [])[-20:]:
        role = item.get("role")
        text = item.get("content")
        if role in {"user", "assistant"} and isinstance(text, str) and text.strip():
            contents.append({
                "role": "user" if role == "user" else "model",
                "parts": [{"text": text[:6000]}],
            })
    contents.append({"role": "user", "parts": [{"text": message}]})

    url = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        + quote(model, safe="-._")
        + ":generateContent"
    )
    try:
        with httpx.Client(timeout=httpx.Timeout(45.0, connect=10.0)) as client:
            response = client.post(
                url,
                headers={"x-goog-api-key": api_key, "Content-Type": "application/json"},
                json={
                    "system_instruction": {"parts": [{"text": SYSTEM_INSTRUCTION}]},
                    "contents": contents,
                    "generationConfig": {"temperature": 0.7, "maxOutputTokens": 2048},
                },
            )
    except httpx.TimeoutException as exc:
        raise GeminiError("AI_PROVIDER_TIMEOUT", "Gemini took too long to respond. Please try again.", 504) from exc
    except httpx.HTTPError as exc:
        raise GeminiError("AI_PROVIDER_UNAVAILABLE", "AVEN could not reach its AI provider. Please try again.", 502) from exc

    if response.status_code == 429:
        raise GeminiError("AI_RATE_LIMITED", "AVEN has reached the current Gemini usage limit. Please try again later.", 503)
    if response.status_code in {401, 403}:
        raise GeminiError("AI_PROVIDER_AUTH_FAILED", "The Gemini API key was rejected. Check the backend configuration.", 503)
    if response.status_code >= 500:
        raise GeminiError("AI_PROVIDER_UNAVAILABLE", "Gemini is temporarily unavailable. Please try again.", 503)
    if response.status_code >= 400:
        raise GeminiError("AI_PROVIDER_REQUEST_FAILED", "Gemini could not process that request.", 502)

    try:
        data = response.json()
        candidate = data["candidates"][0]
        parts = candidate["content"]["parts"]
        answer = "\n".join(part["text"] for part in parts if isinstance(part.get("text"), str)).strip()
    except (ValueError, KeyError, IndexError, TypeError):
        answer = ""

    if not answer:
        raise GeminiError("AI_EMPTY_RESPONSE", "Gemini returned an empty response. Please try rephrasing your message.", 502)
    return answer
