"""Google Gemini Bildmodelle ("Nano Banana") ueber die OpenAI-kompatible Schnittstelle der Gemini API.
POST https://generativelanguage.googleapis.com/v1beta/openai/images/generations  (Authorization: Bearer <Schluessel>)
Live geprueft: Mit einem AI-Studio-Schluessel im Bearer-Header antwortet dieser Weg; der native
generateContent-Weg lehnt den Bearer-Header ab (API_KEY_SERVICE_BLOCKED), dort waere x-goog-api-key noetig.
Bildbearbeitung mit Referenzbildern wird darueber nicht angeboten.
Fehler 429 wird als QuotaExceeded gemeldet (Gratis-Kontingent).
"""
from __future__ import annotations

import base64
import os

import requests

from .. import budget
from .base import GenerationRequest, GenerationResult, Provider, ProviderError, QuotaExceeded

API = "https://generativelanguage.googleapis.com/v1beta/openai"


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
        if req.input_images:
            raise ProviderError("Gemini: Bildbearbeitung mit Referenzbildern ist ueber diesen Zugang nicht verfuegbar.")
        r = self.http.post(f"{API}/images/generations",
                           headers={"Authorization": f"Bearer {self.key}", "Content-Type": "application/json"},
                           json={"model": info.name, "prompt": req.prompt, "n": 1,
                                 "response_format": "b64_json"}, timeout=self.timeout)
        try:
            data = r.json()
        except ValueError:
            raise ProviderError(f"HTTP {r.status_code}: keine JSON-Antwort")
        if isinstance(data, list):  # Fehler kommen hier teils als Liste
            data = data[0] if data else {}
        if r.status_code >= 400:
            err = data.get("error", {}) if isinstance(data, dict) else {}
            msg = err.get("message", r.text[:200]) if isinstance(err, dict) else str(err)[:200]
            status = err.get("status") if isinstance(err, dict) else None
            if r.status_code == 429 or status == "RESOURCE_EXHAUSTED":
                raise QuotaExceeded(f"Gemini-Kontingent: {msg}")
            raise ProviderError(f"Gemini HTTP {r.status_code}: {msg}")
        items = data.get("data") or []
        if items and items[0].get("b64_json"):
            return GenerationResult(base64.b64decode(items[0]["b64_json"]), req.model)
        raise ProviderError("Gemini lieferte kein Bild.")
