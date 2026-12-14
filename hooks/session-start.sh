#!/usr/bin/env bash
# Beim Start jeder Session: Engine installieren (falls noetig) und Claude die Regel mitgeben.
# Schlaegt nie fehl, damit der Sessionstart nie blockiert wird. Keine Schluessel, keine Bildaufrufe.
ROOT="${CLAUDE_PLUGIN_ROOT:-$(cd "$(dirname "$0")/.." && pwd)}"

if ! command -v aint-img >/dev/null 2>&1; then
  python3 -m pip install -q --disable-pip-version-check "$ROOT" >/dev/null 2>&1 \
    || python3 -m pip install -q --disable-pip-version-check --break-system-packages "$ROOT" >/dev/null 2>&1 \
    || true
fi

if command -v aint-img >/dev/null 2>&1; then
  STATUS="Engine bereit (Befehl aint-img)."
else
  STATUS="Engine konnte nicht automatisch installiert werden: 'python3 -m pip install $ROOT' ausfuehren."
fi

cat <<EOF
A-Intdesign Image Engine: $STATUS
Wenn der Nutzer ein Bild, Foto, Hero-Bild oder eine Bildserie moechte, oder wenn eine Website/Seite sichtbar
Bilder braucht (leere Hero-Bereiche, Platzhalter), nutze den Skill 'bild-erstellen'. Er ist kostenlos
(Cloudflare Workers AI, Tageslimit). Nichts ohne Freigabe veroeffentlichen. Token nie im Chat abfragen.
EOF
exit 0
