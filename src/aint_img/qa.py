"""Lokale, kostenlose Qualitaetspruefung (technisch). Die inhaltliche Pruefung
(Haende, Text, Logik, KI-Look) macht Claude per Bildansicht, siehe skill/SKILL.md."""
from __future__ import annotations

import io
from dataclasses import dataclass, field

import numpy as np
from PIL import Image


@dataclass
class QAReport:
    passed: bool
    issues: list[str] = field(default_factory=list)
    metrics: dict = field(default_factory=dict)


def ahash(img: Image.Image, size: int = 8) -> int:
    g = np.asarray(img.convert("L").resize((size, size), Image.BILINEAR), dtype=np.float32)
    bits = (g > g.mean()).flatten()
    return int("".join("1" if b else "0" for b in bits), 2)


def hamming(a: int, b: int) -> int:
    return bin(a ^ b).count("1")


def sharpness(img: Image.Image) -> float:
    g = np.asarray(img.convert("L").resize((512, 512)), dtype=np.float32)
    lap = (-4 * g[1:-1, 1:-1] + g[:-2, 1:-1] + g[2:, 1:-1] + g[1:-1, :-2] + g[1:-1, 2:])
    return float(lap.var())


def check(data: bytes, min_side: int = 512, known_hashes: list[int] | None = None) -> QAReport:
    img = Image.open(io.BytesIO(data))
    img.load()
    w, h = img.size
    issues: list[str] = []
    sharp = sharpness(img)
    mean = float(np.asarray(img.convert("L"), dtype=np.float32).mean())
    h_ = ahash(img)
    if min(w, h) < min_side:
        issues.append(f"Aufloesung zu klein ({w}x{h})")
    if sharp < 8:
        issues.append(f"wirkt unscharf (Schaerfe {sharp:.1f})")
    if mean < 25:
        issues.append("zu dunkel")
    elif mean > 235:
        issues.append("ueberbelichtet")
    for k in known_hashes or []:
        if hamming(h_, k) <= 4:
            issues.append("fast identisch mit einem vorhandenen Bild")
            break
    return QAReport(not issues, issues,
                    {"width": w, "height": h, "sharpness": round(sharp, 1),
                     "brightness": round(mean, 1), "ahash": h_})
