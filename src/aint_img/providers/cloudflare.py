"""Cloudflare Workers AI (FLUX). Endpunkt laut offizieller Doku:
POST https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/run/{model}

- flux-1-schnell: JSON-Body {prompt, steps}
- flux-2-*:       multipart/form-data (prompt, width, height, optional input_image_0..3)
Antwort: {"success": true, "result": {"image": "<base64>"}}
"""
from __future__ import annotations

import base64
import io

import requests

from .. import budget, config
from .base import GenerationRequest, GenerationResult, Provider, ProviderError, QuotaExceeded

API = "https://api.cloudflare.com/client/v4"
QUOTA_HINTS = ("daily free allocation", "neurons", "quota", "rate limit")


class CloudflareProvider(Provider):
    name = "cloudflare"

    def __init__(self, token: str | None = None, account: str | None = None,
                 session: requests.Session | None = None, timeout: int = 180):
        # In Cloud-Sessions ersetzt der Proxy den Authorization-Header; dort genuegt ein Platzhalter.
        self.token = token or config.api_token() or "proxy-injected"
        self._account = account or config.account_id()
        self.http = session or requests.Session()
        self.timeout = timeout

    @property
    def headers(self) -> dict:
        return {"Authorization": f"Bearer {self.token}"}

    def account_id(self) -> str:
        if self._account:
            return self._account
        r = self.http.get(f"{API}/accounts", headers=self.headers, timeout=30)
        data = self._json(r)
        accounts = data.get("result") or []
        if len(accounts) != 1:
            raise ProviderError(
                f"{len(accounts)} Accounts gefunden. Bitte CLOUDFLARE_ACCOUNT_ID setzen."
            )
        self._account = accounts[0]["id"]
        return self._account

    @staticmethod
    def _json(resp: requests.Response) -> dict:
        try:
            data = resp.json()
        except ValueError:
            raise ProviderError(f"HTTP {resp.status_code}: keine JSON-Antwort ({resp.text[:200]!r})")
        if resp.status_code >= 400 or data.get("success") is False:
            msg = "; ".join(str(e.get("message", e)) for e in data.get("errors", [])) or resp.text[:200]
            if resp.status_code == 429 or any(h in msg.lower() for h in QUOTA_HINTS):
                raise QuotaExceeded(f"Cloudflare-Kontingent: {msg}")
            raise ProviderError(f"HTTP {resp.status_code}: {msg}")
        return data

    def generate(self, req: GenerationRequest) -> GenerationResult:
        info = budget.MODELS.get(req.model)
        if info is None:
            raise ProviderError(f"Unbekanntes Modell: {req.model}")
        url = f"{API}/accounts/{self.account_id()}/ai/run/{info.name}"

        if info.multipart:
            # files= mit None-Dateinamen erzwingt multipart auch fuer reine Textfelder
            fields = {"prompt": (None, req.prompt), "width": (None, str(req.width)),
                      "height": (None, str(req.height))}
            if req.steps and not info.fixed_steps:
                fields["steps"] = (None, str(req.steps))
            for i, img in enumerate(req.input_images[:4]):
                fields[f"input_image_{i}"] = (f"in{i}.png", io.BytesIO(img), "image/png")
            r = self.http.post(url, headers=self.headers, files=fields, timeout=self.timeout)
        elif info.json_size:  # Leonardo
            body = {"prompt": req.prompt, "width": req.width, "height": req.height,
                    info.steps_key: req.steps or info.default_steps}
            r = self.http.post(url, headers=self.headers, json=body, timeout=self.timeout)
        else:
            body = {"prompt": req.prompt, "steps": req.steps or 4}
            r = self.http.post(url, headers=self.headers, json=body, timeout=self.timeout)

        if r.headers.get("content-type", "").startswith("image/"):
            return GenerationResult(r.content, req.model)
        data = self._json(r)
        b64 = (data.get("result") or {}).get("image")
        if not b64:
            raise ProviderError("Antwort enthielt kein Bild.")
        return GenerationResult(base64.b64decode(b64), req.model)
