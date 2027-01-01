"""Kostenkontrolle: schaetzt Neurons pro Bild und fuehrt ein Tages-Ledger.

Die Werte stammen aus der offiziellen Cloudflare-Preisseite (Workers AI, Stand Dez. 2026).
Wir schaetzen bewusst eher hoch. Das Ledger kennt nur Aufrufe dieser Engine; andere
Nutzung desselben Accounts sieht es nicht. Deshalb liegt das Limit unter den 10.000
Gratis-Neurons und ein Quota-Fehler von Cloudflare wird zusaetzlich abgefangen.
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from . import config


class BudgetExceeded(Exception):
    pass


@dataclass(frozen=True)
class ModelInfo:
    name: str           # Workers-AI-Modell-ID
    multipart: bool     # FLUX.2 erwartet multipart/form-data
    fixed_steps: bool
    steps_key: str = "steps"   # Leonardo-Modelle nutzen num_steps + width/height im JSON
    default_steps: int | None = None
    json_size: bool = False    # width/height im JSON-Body mitsenden
    provider: str = "cloudflare"


MODELS: dict[str, ModelInfo] = {
    "flux-1-schnell": ModelInfo("@cf/black-forest-labs/flux-1-schnell", False, False),
    "flux-2-klein-4b": ModelInfo("@cf/black-forest-labs/flux-2-klein-4b", True, True),
    "flux-2-klein-9b": ModelInfo("@cf/black-forest-labs/flux-2-klein-9b", True, True),
    "flux-2-dev": ModelInfo("@cf/black-forest-labs/flux-2-dev", True, False),
    # Leonardo (Partnermodelle): gut bei Text im Bild, aber teuer im Gratislimit (ca. 4 Bilder/Tag)
    "leonardo-phoenix": ModelInfo("@cf/leonardo/phoenix-1.0", False, False, "num_steps", 20, True),
    "leonardo-lucid": ModelInfo("@cf/leonardo/lucid-origin", False, False, "steps", 20, True),
    # Google Gemini (Gratis-Kontingent fuer Bilder unsicher; Einheit = 1 Bild)
    "gemini-flash-image": ModelInfo("gemini-2.5-flash-image", False, False, provider="gemini"),
    "gemini-flash-image-2": ModelInfo("gemini-3.1-flash-image", False, False, provider="gemini"),
}

# Qualitaetsstufen -> Modell
QUALITY = {"draft": "flux-1-schnell", "fast": "flux-2-klein-4b", "best": "flux-2-klein-9b",
           "text": "leonardo-phoenix", "graphic": "leonardo-lucid", "gemini": "gemini-flash-image"}

# Ausweichreihenfolge, wenn Tageslimit oder Kontingent erreicht sind
FALLBACKS = {"fast": ["gemini"], "best": ["fast", "gemini"], "draft": ["fast"], "text": ["gemini"],
             "graphic": ["gemini"], "gemini": ["fast"]}


def _tiles(w: int, h: int) -> int:
    return math.ceil(w / 512) * math.ceil(h / 512)


def estimate_neurons(model: str, width: int, height: int, steps: int | None = None,
                     n_inputs: int = 0) -> float:
    """Konservative Schaetzung der Neurons fuer ein Bild."""
    if model == "flux-1-schnell":
        s = steps or 4
        return 4.80 * _tiles(width, height) + 9.60 * s
    if model == "flux-2-klein-4b":
        return 26.05 * (_tiles(width, height) + n_inputs)  # Eingabebilder konservativ mitgezaehlt
    if model == "flux-2-klein-9b":
        mp = max(1, math.ceil(width * height / 1_048_576))
        return 1363.64 + 181.82 * (mp - 1) + 340.0 * n_inputs
    if model == "flux-2-dev":
        s = steps or 20
        return 37.5 * (_tiles(width, height) + n_inputs) * s
    if model in ("leonardo-phoenix", "leonardo-lucid"):
        per_tile, per_step = (530.0, 10.0) if model == "leonardo-phoenix" else (636.0, 12.0)
        return per_tile * _tiles(width, height) + per_step * (steps or MODELS[model].default_steps)
    if model.startswith("gemini"):
        return 1.0  # Einheit: Bilder
    raise KeyError(f"Unbekanntes Modell: {model}")


def _today() -> str:
    # Cloudflare setzt das Tageskontingent um 00:00 UTC zurueck.
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


class Ledger:
    def __init__(self, path: Path | None = None, cap: float | None = None):
        self.path = path or (config.data_dir() / "ledger.jsonl")
        self.cap = config.daily_cap() if cap is None else cap

    def _entries(self):
        if not self.path.exists():
            return
        for line in self.path.read_text().splitlines():
            if line.strip():
                try:
                    yield json.loads(line)
                except json.JSONDecodeError:
                    continue

    def used_today(self) -> float:
        d = _today()
        return sum(e.get("neurons", 0) for e in self._entries() if e.get("day") == d)

    def remaining(self) -> float:
        return max(0.0, self.cap - self.used_today())

    def check(self, neurons: float) -> None:
        if neurons > self.remaining():
            raise BudgetExceeded(
                f"Tageslimit erreicht: benoetigt ca. {neurons:.0f}, uebrig ca. {self.remaining():.0f} "
                f"von {self.cap:.0f} Neurons (Reset 00:00 UTC). Es wurde nichts erzeugt."
            )

    def record(self, neurons: float, model: str, project: str, note: str = "") -> None:
        entry = {"day": _today(), "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                 "neurons": round(neurons, 2), "model": model, "project": project, "note": note}
        with self.path.open("a") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")

    def per_project(self) -> dict[str, float]:
        out: dict[str, float] = {}
        for e in self._entries():
            out[e.get("project", "-")] = out.get(e.get("project", "-"), 0) + e.get("neurons", 0)
        return out


def ledger_for(provider: str) -> "Ledger":
    """Eigenes Ledger und Tageslimit je Anbieter. Gemini-Limit (Bilder/Tag) konservativ, per Umgebung aenderbar."""
    import os
    if provider == "gemini":
        return Ledger(config.data_dir() / "ledger-gemini.jsonl", float(os.environ.get("AINT_IMG_GEMINI_DAILY_CAP", 20)))
    return Ledger()
