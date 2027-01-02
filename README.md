# A-Intdesign Image Engine

Kostenlose, natuerlich wirkende Bilder per Claude-Code-Skill. Generator: **FLUX.2 auf Cloudflare Workers AI**
(10.000 Neurons/Tag gratis). Die Engine stoppt bei 9.000 Neurons/Tag und erzeugt nie kostenpflichtige Aufrufe.

## Als Plugin (empfohlen, auch iPad/Handy ueber Claude Code im Web)
Dieses Repo ist Plugin und Marketplace zugleich:
```
/plugin marketplace add abuzerkivanc31-dotcom/aint-image-engine
/plugin install aint-image-engine@aint-tools
```
Beim Sessionstart installiert ein Hook die Engine und gibt Claude die Regel mit, Bilder zu erzeugen.
Den Cloudflare-Token legst du in der Umgebung ab (siehe Einrichtung), nie im Plugin.

## Einrichtung
1. Cloudflare-Dashboard -> AI -> Workers AI -> *Use REST API* -> API-Token (Workers AI Read + Edit).
2. Umgebung setzen (nie ins Repo): `CLOUDFLARE_API_TOKEN`, optional `CLOUDFLARE_ACCOUNT_ID`.
   In Claude-Code-Cloud-Sessions: Token als Netzwerk-Secret fuer `api.cloudflare.com` hinterlegen und
   `CLOUDFLARE_API_TOKEN=proxy-injected` setzen.
3. `pip install -e .` und `aint-img doctor`.
4. `aint-img install-skill` kopiert den Skill nach `~/.claude/skills/bild-erstellen` und traegt eine Regel in
   `~/.claude/CLAUDE.md` ein, damit Claude in jedem Chat Bilder erzeugt (auch von selbst, wenn Seiten Bilder brauchen).

## Weitere Anbieter
- Leonardo Phoenix/Lucid (Cloudflare, `--quality text|graphic`): gut bei kurzem Text im Bild, aber nur ca. 2-3 Bilder/Tag.
- Google Gemini (`--quality gemini`): Schluessel von aistudio.google.com/apikey als Netzwerk-Secret vom Typ **Bearer** (Host `generativelanguage.googleapis.com`) oder `GEMINI_API_KEY`. Ein `x-goog-api-key`-Eintrag passt nicht zum aktuellen Code. Gratis-Kontingent fuer Bilder ist nicht gesichert; Limit per `AINT_IMG_GEMINI_DAILY_CAP` (Standard 20 Bilder/Tag).
- Automatisches Ausweichen bei erreichtem Limit: siehe `budget.FALLBACKS`.

## Benutzung
```
aint-img generate "indoor go-kart track, visitors at a worn fence" --project Raceland --aspect 16:9
aint-img generate "..." --quality best          # klein-9b, ca. 13x teurer im Limit
aint-img edit "put the sofa of image 0 into the room of image 1" --image a.jpg --image b.jpg
aint-img series plan.json --dry-run              # Kosten und Prompts vorab
aint-img budget
```

## Warum die Bilder weniger nach KI aussehen
`prompt.py` entfernt Hype-Woerter ("8k", "stunning", "cinematic" ...) und ergaenzt ein Dokumentarfoto-Rezept
(konkrete Kamera, vorhandenes Licht, Gebrauchsspuren, beilaeufiger Hintergrund). Die Pruefung auf KI-Look macht
Claude im Skill selbst per Bildansicht; `qa.py` prueft nur Technik (Aufloesung, Schaerfe, Helligkeit, Duplikate).

## Grenzen (ehrlich)
- Kein Bild hat die Qualitaet von ChatGPT garantiert; FLUX.2 ist bei Fotos stark, bei Text/Logos im Bild schwach.
- Das Ledger kennt nur Aufrufe dieser Engine. Laeuft der Account auf einem bezahlten Workers-Plan, wuerde
  Cloudflare ueber 10.000 Neurons abrechnen: im Gratis-Plan bleiben, das Limit nicht erhoehen.
- Neuron-Kosten sind konservative Schaetzungen aus der Cloudflare-Preisseite.
- Noch nicht gebaut: R2-Upload, weitere Provider (OpenAI/BFL). Die Provider-Schnittstelle ist dafuer vorbereitet.

## Tests
`pytest` (offline, mit Fake-HTTP; keine Netzwerk- und keine Neuron-Kosten).
