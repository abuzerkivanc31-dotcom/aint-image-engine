"""Kommandozeile: aint-img generate | edit | series | budget | doctor | install-skill"""
from __future__ import annotations

import argparse
import io
import json
import sys
from pathlib import Path

from PIL import Image

from . import budget, config, engine, prompt as prompt_mod
from .providers import ProviderError, get_provider

SKILL_MARK_START = "<!-- aint-img:start -->"
SKILL_MARK_END = "<!-- aint-img:end -->"
CLAUDE_RULE = f"""{SKILL_MARK_START}
## Bilder erstellen (A-Intdesign Image Engine)
Wenn der Nutzer ein Bild, Foto, Hero-Bild oder eine Bildserie moechte, oder wenn eine Website/Seite
sichtbar Bilder braucht (leere Hero-Bereiche, Platzhalter), nutze den Skill `bild-erstellen`
(Befehl `aint-img`). Die Engine ist kostenlos (Cloudflare Workers AI) und hat ein Tageslimit.
Nichts ohne Freigabe veroeffentlichen.
{SKILL_MARK_END}
"""


def prepare_input(data: bytes, max_side: int = 480) -> bytes:
    """FLUX.2 nimmt Eingabebilder kleiner als 512x512."""
    img = Image.open(io.BytesIO(data)).convert("RGB")
    img.thumbnail((max_side, max_side))
    buf = io.BytesIO()
    img.save(buf, "PNG")
    return buf.getvalue()


def _job_from(args, subject, **over) -> engine.Job:
    d = dict(subject=subject, project=args.project, style=args.style, aspect=args.aspect,
             quality=args.quality, raw=args.raw)
    d.update(over)
    return engine.Job(**d)


def _emit(args, payload: dict, text: str) -> None:
    print(json.dumps(payload, ensure_ascii=False, indent=2) if args.json else text)


def _run_jobs(args, jobs: list[engine.Job]) -> int:
    ledgers: dict = {}
    if args.no_fallback:
        for j in jobs:
            j.fallback = False
    plans = [engine.plan(j) for j in jobs]
    if args.dry_run:
        rows = [{"slug": j.slug, "model": m, "size": [w, h], "neurons": round(c, 1), "prompt": t,
                 "provider": budget.MODELS[m].provider} for j, (t, m, w, h, c) in zip(jobs, plans)]
        cf = budget.ledger_for("cloudflare")
        total = sum(r["neurons"] for r in rows if r["provider"] == "cloudflare")
        _emit(args, {"dry_run": True, "total_neurons": round(total, 1), "remaining": round(cf.remaining(), 1),
                     "jobs": rows},
              "\n".join(f"- {r['model']} {r['size']} ~{r['neurons']} Einheiten\n  {r['prompt']}" for r in rows)
              + f"\nCloudflare gesamt ~{total:.0f} Neurons, uebrig heute ~{cf.remaining():.0f}")
        return 0
    results, failed, code = [], 0, 0
    for j in jobs:
        try:
            o = engine.run_with_fallback(j, ledgers=ledgers)
        except budget.BudgetExceeded as e:
            results.append({"slug": j.slug, "error": str(e)})
            failed, code = failed + 1, 3
            break
        except ProviderError as e:
            results.append({"slug": j.slug, "error": str(e)})
            failed += 1
            continue
        if o.error:
            results.append({"slug": j.slug, "error": o.error, "notes": o.notes})
            failed += 1
            break
        results.append({"slug": j.slug, "path": str(o.path), "model": o.model, "tier": o.tier,
                        "neurons": round(o.neurons, 1), "qa_passed": o.qa.passed, "qa_issues": o.qa.issues,
                        "fallback_notes": o.notes, "prompt": o.prompt})
    usage = {p: {"used": round(l.used_today(), 1), "remaining": round(l.remaining(), 1)} for p, l in ledgers.items()}
    def line(r):
        if "path" not in r:
            return f"STOPP: {r['error']}" if code == 3 else f"FEHLER {r.get('slug')}: {r['error']}"
        extra = f"  [QA: {', '.join(r['qa_issues'])}]" if r["qa_issues"] else ""
        fb = f"  (ausgewichen: {'; '.join(r['fallback_notes'])})" if r["fallback_notes"] else ""
        return f"OK  {r['path']}  [{r['tier']}]{extra}{fb}"
    _emit(args, {"results": results, "usage": usage},
          "\n".join(line(r) for r in results) + "\n" + "  ".join(f"{p}: ~{u['used']:.0f} genutzt, ~{u['remaining']:.0f} uebrig" for p, u in usage.items()))
    return code or (1 if failed else 0)


def cmd_generate(args) -> int:
    jobs = []
    for i in range(args.n):
        slug = args.slug or args.subject[:30]
        jobs.append(_job_from(args, args.subject, slug=f"{slug}-v{i + 1}" if args.n > 1 else slug))
    return _run_jobs(args, jobs)


def cmd_edit(args) -> int:
    imgs = [prepare_input(Path(p).read_bytes()) for p in args.image]
    job = _job_from(args, args.subject, raw=True, slug=args.slug or "edit", input_images=imgs)
    return _run_jobs(args, [job])


def cmd_series(args) -> int:
    plan = json.loads(Path(args.plan).read_text())
    jobs = [_job_from(args, s["subject"], slug=s.get("slug"), style=s.get("style", args.style),
                      aspect=s.get("aspect", args.aspect), quality=s.get("quality", args.quality))
            for s in plan["shots"]]
    if plan.get("project"):
        for j in jobs:
            j.project = plan["project"]
    return _run_jobs(args, jobs)


def cmd_budget(args) -> int:
    data, lines = {}, []
    for name, unit in (("cloudflare", "Neurons"), ("gemini", "Bilder")):
        led = budget.ledger_for(name)
        data[name] = {"used_today": round(led.used_today(), 1), "cap": led.cap,
                      "remaining": round(led.remaining(), 1), "per_project": led.per_project()}
        lines.append(f"{name}: heute ~{led.used_today():.0f} / {led.cap:.0f} {unit} (uebrig ~{led.remaining():.0f})")
        lines += [f"    {p}: ~{n:.0f}" for p, n in led.per_project().items()]
    _emit(args, data, "\n".join(lines))
    return 0


def cmd_doctor(args) -> int:
    p = get_provider("cloudflare")
    try:
        acc = p.account_id()
        print(f"OK Verbindung zu Cloudflare, Account {acc[:6]}...")
        return 0
    except Exception as e:  # noqa: BLE001 (Diagnosebefehl)
        print(f"PROBLEM: {e}")
        print("Pruefe CLOUDFLARE_API_TOKEN (Workers AI Read+Edit) und CLOUDFLARE_ACCOUNT_ID.")
        return 2


def cmd_install_skill(args) -> int:
    src = Path(__file__).resolve().parents[2] / "skills" / "bild-erstellen" / "SKILL.md"
    if not src.exists():
        print("SKILL.md nicht gefunden (nur bei Installation aus dem Repo-Ordner moeglich). "
              "Besser: das Plugin aus dem Repo nutzen.")
        return 2
    home = Path(args.claude_home).expanduser()
    dst = home / "skills" / "bild-erstellen" / "SKILL.md"
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(src.read_text())
    md = home / "CLAUDE.md"
    cur = md.read_text() if md.exists() else ""
    if SKILL_MARK_START in cur:
        pre, rest = cur.split(SKILL_MARK_START, 1)
        post = rest.split(SKILL_MARK_END, 1)[1] if SKILL_MARK_END in rest else ""
        cur = pre.rstrip() + ("\n\n" if pre.strip() else "") + CLAUDE_RULE + post.lstrip("\n")
    else:
        cur = cur.rstrip() + ("\n\n" if cur.strip() else "") + CLAUDE_RULE
    md.write_text(cur)
    print(f"Skill installiert: {dst}\nRegel eingetragen: {md}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="aint-img", description="A-Intdesign Image Engine (kostenlos, FLUX.2)")
    sub = ap.add_subparsers(dest="cmd", required=True)

    def common(p):
        p.add_argument("--project", default="allgemein")
        p.add_argument("--style", default="foto", choices=list(prompt_mod.STYLES))
        p.add_argument("--aspect", default="1:1", choices=list(prompt_mod.ASPECTS))
        p.add_argument("--quality", default="fast", choices=list(budget.QUALITY),
                       help="draft=schnell, fast=klein-4b (Standard), best=klein-9b (~13x teurer), text=Leonardo Phoenix "
                            "(Text im Bild, ~2-3 Bilder/Tag), graphic=Leonardo Lucid (Grafik/Mockups), gemini=Google Gemini")
        p.add_argument("--raw", action="store_true", help="Prompt unveraendert senden")
        p.add_argument("--dry-run", action="store_true", help="nur Prompt und Kosten zeigen")
        p.add_argument("--no-fallback", action="store_true", help="nicht auf andere Anbieter ausweichen")
        p.add_argument("--json", action="store_true")

    g = sub.add_parser("generate", help="Bild(er) erzeugen")
    g.add_argument("subject", help="Motiv, am besten englisch und konkret")
    g.add_argument("-n", type=int, default=1)
    g.add_argument("--slug")
    common(g)
    g.set_defaults(fn=cmd_generate)

    e = sub.add_parser("edit", help="vorhandene Bilder als Referenz/Bearbeitung nutzen (max. 4, werden auf <512 px verkleinert)")
    e.add_argument("subject", help="Anweisung, z. B. 'place the sofa from image 0 in the room of image 1'")
    e.add_argument("--image", action="append", required=True)
    e.add_argument("--slug")
    common(e)
    e.set_defaults(fn=cmd_edit)

    s = sub.add_parser("series", help="Serie aus Plan-JSON")
    s.add_argument("plan")
    common(s)
    s.set_defaults(fn=cmd_series)

    b = sub.add_parser("budget", help="Tagesverbrauch zeigen")
    b.add_argument("--json", action="store_true")
    b.set_defaults(fn=cmd_budget)

    d = sub.add_parser("doctor", help="Verbindung pruefen (kein Bild, kein Verbrauch)")
    d.set_defaults(fn=cmd_doctor)

    i = sub.add_parser("install-skill", help="Skill und globale Regel nach ~/.claude installieren")
    i.add_argument("--claude-home", default="~/.claude")
    i.set_defaults(fn=cmd_install_skill)
    return ap


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
