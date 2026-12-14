"""Konfiguration. Alles ueber Umgebungsvariablen ueberschreibbar, keine Schluessel im Code."""
from __future__ import annotations

import os
from pathlib import Path

# Cloudflare Workers AI: 10.000 Neurons/Tag gratis. Wir bleiben bewusst darunter.
FREE_DAILY_NEURONS = 10_000
DEFAULT_DAILY_CAP = 9_000


def data_dir() -> Path:
    p = Path(os.environ.get("AINT_IMG_HOME", Path.home() / ".aint-img"))
    p.mkdir(parents=True, exist_ok=True)
    return p


def output_dir() -> Path:
    p = Path(os.environ.get("AINT_IMG_OUT", Path.home() / "aint-images"))
    p.mkdir(parents=True, exist_ok=True)
    return p


def daily_cap() -> float:
    return float(os.environ.get("AINT_IMG_DAILY_CAP", DEFAULT_DAILY_CAP))


def api_token() -> str | None:
    return os.environ.get("CLOUDFLARE_API_TOKEN")


def account_id() -> str | None:
    return os.environ.get("CLOUDFLARE_ACCOUNT_ID")
