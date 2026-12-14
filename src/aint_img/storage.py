"""Lokale Ablage: <out>/<projekt>/<datum>/<slug>-<zeit>.jpg plus <name>.json mit Metadaten.
Cloudflare R2 ist bewusst noch nicht eingebunden (optional, spaeter; Veroeffentlichung nur nach Freigabe)."""
from __future__ import annotations

import io
import json
import re
from datetime import datetime
from pathlib import Path

from PIL import Image, ImageFile

from . import config

# Pillow bricht mit optimize=True bei sehr detailreichen Bildern sonst mit "broken data stream" ab.
ImageFile.MAXBLOCK = 2 ** 25


def slugify(text: str, maxlen: int = 40) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return (s or "bild")[:maxlen].strip("-")


def to_jpeg(data: bytes, quality: int = 93) -> bytes:
    img = Image.open(io.BytesIO(data)).convert("RGB")
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=quality, subsampling=0, optimize=True)
    return buf.getvalue()


def project_dir(project: str, base: Path | None = None) -> Path:
    d = (base or config.output_dir()) / slugify(project, 60) / datetime.now().strftime("%Y-%m-%d")
    d.mkdir(parents=True, exist_ok=True)
    return d


def save(data: bytes, project: str, slug: str, meta: dict, base: Path | None = None) -> Path:
    d = project_dir(project, base)
    stem = f"{slugify(slug)}-{datetime.now().strftime('%H%M%S%f')[:9]}"
    path = d / f"{stem}.jpg"
    path.write_bytes(to_jpeg(data))
    (d / f"{stem}.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2))
    return path
