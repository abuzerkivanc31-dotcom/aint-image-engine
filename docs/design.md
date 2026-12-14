# Design (Kurzfassung, vom Nutzer freigegeben im Chat am 2026-12-14)

**Ziel:** In jedem Claude-Code-Chat "erstelle ein Bild" sagen koennen (oder Claude erkennt selbst, dass Bilder
fehlen) und ein natuerlich wirkendes Foto bekommen, ohne Kosten pro Bild.

**Nicht-Ziele:** Bezahl-APIs (OpenAI, BFL) im ersten Schritt; feste Kunden-"Bildsprache"; automatische Veroeffentlichung.

**Ansaetze:** (A) Cloudflare Workers AI, gratis, Konto vorhanden -> gewaehlt. (B) Pollinations, gratis aber unbestaendig
-> nicht gewaehlt. (C) OpenAI/BFL, bezahlt -> spaeter als zusaetzlicher Provider moeglich. (D) Gemini, im Gratistarif
laut Forum meist ohne Bildgenerierung -> verworfen.

**Architektur:** Python-CLI `aint-img` + Skill `bild-erstellen`. Provider-Interface (`providers/base.py`),
Prompt-Builder mit Realismus-Rezept, Neuron-Ledger mit Tageslimit, lokale QA, lokale Ablage mit Metadaten.

**Entscheidungen aus Tests (2026-12-14):** Standardmodell `flux-2-klein-4b` (ca. 104 Neurons/MP, ca. 85 Bilder/Tag),
`flux-2-klein-9b` fuer Hero-Bilder (ca. 1.364 Neurons/MP). Dokumentarfoto-Prompts wirken deutlich weniger nach KI als
Hochglanz-Prompts.

**Offen:** R2-Ablage, weitere Provider, Plugin-Packaging fuer Cloud-Sessions.
