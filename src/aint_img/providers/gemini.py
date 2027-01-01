"""Google Gemini Bildmodelle ("Nano Banana") ueber die Gemini API.
Endpunkt laut offizieller Doku (ai.google.dev/gemini-api/docs/image-generation):
POST https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent
Header x-goog-api-key. Antwort: candidates[0].content.parts[].inlineData.data (base64).
Das Gratis-Kontingent fuer Bilder ist nicht sicher dokumentiert: Fehler 429 wird als QuotaExceeded gemeldet.
"""
from __future__ import annotations

import base64
import os

import requests

from .. import budget
from .base import GenerationRequest, GenerationResult, Provider, ProviderError, QuotaExceeded

API = "https://generativelanguage.googleapis.com/v1beta"


class GeminiProvider(Provider):
    name = "gemini"

    def __init__(self, key: str | None = None, session: requests.Session | None = None, timeout: int = 180):
        # In Cloud-Sessions ersetzt der Proxy den Header; der Platzhalter genuegt dann.
        self.key = key or os.environ.get("GEMINI_API_KEY") or "proxy-injected"
        self.http = session or requests.Session()
        self.timeout = timeout

    def generate(self, req: GenerationRequest) -> GenerationResult:
        info = budget.MODELS.get(req.model)
        if info is None or info.provider != "gemini":
            raise ProviderError(f"Kein Gemini-Modell: {req.model}")
        parts: list[dict] = [{"text": req.prompt}]
        for img in req.input_images[:4]:
            parts.append({"inline_data": {"mime_type": "image/png", "data": base64.b64encode(img).decode()}})
        r = self.http.post(f"{API}/models/{info.name}:generateContent",
                           headers={"x-goog-api-key": self.key, "Content-Type": "application/json"},
                           json={"contents": [{"parts": parts}]}, timeout=self.timeout)
        try:
            data = r.json()
        except ValueError:
            raise ProviderError(f"HTTP {r.status_code}: keine JSON-Antwort")
        if r.status_code >= 400:
            err = data.get("error", {}) if isinstance(data, dict) else {}
            msg = err.get("message", r.text[:200])
            if r.status_code == 429 or err.get("status") == "RESOURCE_EXHAUSTED":
                raise QuotaExceeded(f"Gemini-Kontingent: {msg}")
            raise ProviderError(f"Gemini HTTP {r.status_code}: {msg}")
        for cand in data.get("candidates", []):
            for part in (cand.get("content") or {}).get("parts", []):
                inline = part.get("inlineData") or part.get("inline_data")
                if inline and inline.get("data"):
                    return GenerationResult(base64.b64decode(inline["data"]), req.model)
        reason = (data.get("candidates") or [{}])[0].get("finishReason", "kein Bild in der Antwort")
        raise ProviderError(f"Gemini lieferte kein Bild ({reason}).")
