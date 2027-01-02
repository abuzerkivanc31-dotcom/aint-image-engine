---
name: bild-erstellen
description: Erstellt fotorealistische Bilder und Bildserien kostenlos mit der A-Intdesign Image Engine (FLUX.2 auf Cloudflare Workers AI). Nutzen, wenn der Nutzer ein Bild, Foto, Hero-Bild, eine Bildserie oder Bildbearbeitung moechte ("erstelle ein Bild", "Bilder fuer die Website", "Hero-Foto"), und proaktiv, wenn eine Website oder Seite sichtbar Bilder braucht (leere Hero-Bereiche, Platzhalter) und Bilder sie klar verbessern wuerden.
---

# Bild erstellen (A-Intdesign Image Engine)

Kostenlose Bilder, die nicht nach KI aussehen. Befehl: `aint-img`. Tageslimit ca. 9.000 von 10.000
Gratis-Neurons (Cloudflare), die Engine stoppt vorher selbst. Es entstehen keine Kosten.

## 0. Vorbereitung (nur wenn `aint-img` fehlt)
- Pruefen: `aint-img budget`. Das Plugin installiert die Engine beim Sessionstart selbst. Fehlt der Befehl
  trotzdem: `python3 -m pip install <Plugin-Ordner>` (Pfad steht in der Hook-Meldung) und danach `aint-img doctor`.
- `doctor` meldet fehlenden Token oder Account. Den Token nie im Chat abfragen: er liegt in der Umgebung
  (`CLOUDFLARE_API_TOKEN`, Workers AI Read+Edit; in Cloud-Sessions ueber ein Netzwerk-Secret fuer
  `api.cloudflare.com`, dann reicht `CLOUDFLARE_API_TOKEN=proxy-injected`).

## 1. Planen
- Motiv aus dem Wunsch des Nutzers ableiten, **auf Englisch, konkret und alltaeglich** beschreiben:
  Ort, Gegenstaende, Personen von hinten oder seitlich, Gebrauchsspuren. Keine Hype-Woerter.
- Stil waehlen: `foto` (Standard), `interior`, `exterior`, `product`, `food`, `portrait`, `aerial`.
- Format: `16:9` fuer Website-Header, `1:1`, `4:5`, `9:16` usw.
- Qualitaet: `fast` (Standard, klein-4b, ca. 100 Bilder/Tag), `best` (klein-9b, ca. 6 Bilder/Tag, nur fuer
  Hero-Bilder), `draft` (schnell, nur Ideen), `text` (Leonardo Phoenix: kann kurze Schrift/Schilder im Bild, aber nur ca. 2-3 Bilder/Tag im 16:9-Format, nur wenn Text im Bild wirklich noetig ist; Text kurz halten, lange Zeilen werden gekuerzt), `graphic` (Leonardo Lucid, Grafik/Mockups, ungetestet), `gemini` (Google Gemini, nur nutzbar wenn ein Gemini-Schluessel hinterlegt ist; das Gratis-Kontingent fuer Bilder ist nicht sicher).
  Ist das Tageslimit eines Anbieters erreicht, weicht die Engine automatisch aus (fast -> gemini, best -> fast -> gemini); mit `--no-fallback` abschaltbar. Gemini-Schluessel nur ueber das Netzwerk-Secret fuer `generativelanguage.googleapis.com` (Typ Bearer, nicht `x-goog-api-key`), nie im Chat.
- Bei Serien: Plan-JSON `{"project": "Kunde", "shots": [{"slug": "hero", "subject": "...", "aspect": "16:9"}, ...]}`
  schreiben und zuerst `aint-img series plan.json --dry-run` zeigen (Kosten und Prompts).

## 2. Erzeugen
```
aint-img generate "<englisches Motiv>" --project "<Kunde>" --aspect 16:9 [--quality best] [-n 2] --json
aint-img series plan.json --json
aint-img edit "<Anweisung>" --image a.jpg --image b.jpg --project "<Kunde>" --json
```
`edit` nutzt FLUX.2-Referenzbilder (max. 4, werden auf unter 512 px verkleinert, daher eher Stil-/Objekt-Referenz
als pixelgenaue Retusche). Die Anweisung bezieht sich auf "image 0", "image 1" ...

## 3. Pruefen (immer selbst ansehen)
Jedes Bild mit dem Read-Tool ansehen. Pruefen auf: KI-Look (zu glatt, zu perfekt, zu dramatisches Licht),
verformte Haende/Gesichter, Text oder Logos im Bild (meist fehlerhaft), unlogische Details, passt zum Wunsch.
Die Engine meldet `qa_issues` (Aufloesung, Schaerfe, Helligkeit, Duplikate). Schlechte Bilder einmal mit
angepasstem Motiv neu erzeugen (weniger Elemente, mehr Alltag), nicht mehr als zweimal pro Motiv.
Echten Text, Logos und Kundenmarken nie aus dem Bild erwarten: spaeter im Layout ergaenzen.

## 4. Praesentieren
Kurz zeigen: Pfad, Motiv, Modell, was gut/schwach ist, Verbrauch heute (`aint-img budget`).
Bei Serien eine Uebersicht in einer Tabelle. Ehrlich benennen, was noch nach KI aussieht.

## Regeln
- Nichts veroeffentlichen, hochladen oder in Kundenprojekte einbauen ohne ausdrueckliche Freigabe.
- Keine Schluessel in Dateien, Commits oder Chat.
- Keine Bilder echter, erkennbarer Personen oder fremder Marken erfinden.
- Bei Meldung "Tageslimit erreicht": nicht umgehen, Reset 00:00 UTC (ca. 1:00/2:00 Uhr deutscher Zeit) nennen.
