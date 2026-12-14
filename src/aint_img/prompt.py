"""Prompt-Aufbau fuer natuerlich wirkende Fotos.

Erkenntnis aus den Tests: Hype-Woerter ("stunning", "8k", "masterpiece", "cinematic")
und perfekte Szenen erzeugen den typischen KI-Look. Ein Dokumentarfoto-Rezept mit
konkreter Kamera, vorhandenem Licht, Gebrauchsspuren und beilaeufigem Hintergrund
wirkt deutlich echter.
"""
from __future__ import annotations

import re

# Begriffe, die FLUX in Richtung "KI-Glanzbild" druecken.
HYPE_WORDS = [
    "stunning", "breathtaking", "masterpiece", "ultra detailed", "ultra-detailed", "hyperrealistic",
    "hyper-realistic", "hyper realistic", "8k", "4k", "16k", "hdr", "cinematic", "epic", "award-winning",
    "award winning", "trending on artstation", "perfect", "flawless", "ultra realistic", "ultra-realistic",
    "photorealistic", "beautiful", "gorgeous", "highly detailed", "unreal engine", "octane render",
]

_BASE = ("Candid documentary photograph, shot on {camera}, {light}, natural imperfections, "
         "realistic color, subtle natural film grain, no stylization, no retouching")

STYLES: dict[str, dict[str, str]] = {
    "foto": {
        "camera": "a Canon EOS R6 with a 35mm f/2.8 lens, handheld, slightly imperfect framing",
        "light": "available light only",
        "extra": "lived-in surroundings with wear, scuffs and clutter, ordinary people in the background",
    },
    "interior": {
        "camera": "a Sony A7 III with a 24mm f/4 lens on a tripod, straight verticals",
        "light": "soft daylight from the windows mixed with warm lamps",
        "extra": "real furniture with slight signs of use, a few personal objects, true-to-life materials",
    },
    "exterior": {
        "camera": "a Nikon Z6 with a 28mm lens, eye level",
        "light": "overcast daylight, soft shadows",
        "extra": "weathered surfaces, parked cars, cables and signs as in a real street",
    },
    "product": {
        "camera": "a Canon EOS R5 with a 100mm macro lens, softbox from the left",
        "light": "soft studio light with gentle falloff",
        "extra": "tiny dust and fingerprints, real material texture, neutral backdrop",
    },
    "food": {
        "camera": "a Fujifilm X-T4 with a 50mm f/2 lens, 45 degree angle",
        "light": "soft window light from the side",
        "extra": "slightly messy plating, crumbs and drops, a real table with wear",
    },
    "portrait": {
        "camera": "a Canon EOS R6 with an 85mm f/1.8 lens",
        "light": "soft natural window light",
        "extra": "natural skin texture with pores and small imperfections, asymmetric expression, unposed",
    },
    "aerial": {
        "camera": "a DJI Mavic 3 drone camera, 24mm equivalent",
        "light": "midday light with hazy air",
        "extra": "ordinary rooftops, parked cars, real everyday clutter",
    },
}

ASPECTS = {
    "1:1": (1024, 1024),
    "16:9": (1344, 768),
    "3:2": (1216, 832),
    "4:3": (1152, 896),
    "4:5": (896, 1120),
    "3:4": (896, 1152),
    "9:16": (768, 1344),
}


def strip_hype(text: str) -> str:
    out = text
    for w in HYPE_WORDS:
        out = re.sub(rf"\b{re.escape(w)}\b", "", out, flags=re.IGNORECASE)
    out = re.sub(r"\s*,\s*(,\s*)+", ", ", out)
    out = re.sub(r"\s{2,}", " ", out)
    return out.strip(" ,.")


def build_prompt(subject: str, style: str = "foto", raw: bool = False) -> str:
    """Baut den Endprompt. Das Motiv sollte englisch und konkret sein."""
    subject = subject.strip()
    if raw:
        return subject
    if style not in STYLES:
        raise ValueError(f"Unbekannter Stil '{style}'. Moeglich: {', '.join(STYLES)}")
    s = STYLES[style]
    base = _BASE.format(camera=s["camera"], light=s["light"])
    return f"{base}. {strip_hype(subject)}. {s['extra']}."
