"""Orchestrierung: Prompt bauen -> Budget pruefen -> generieren -> QA -> speichern."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from . import budget, prompt as prompt_mod, qa, storage
from .providers import GenerationRequest, Provider, QuotaExceeded


@dataclass
class Job:
    subject: str
    project: str = "allgemein"
    style: str = "foto"
    aspect: str = "1:1"
    quality: str = "fast"          # draft | fast | best
    raw: bool = False
    slug: str | None = None
    input_images: list[bytes] = field(default_factory=list)
    fallback: bool = True


@dataclass
class Outcome:
    path: Path | None
    prompt: str
    model: str
    neurons: float
    qa: qa.QAReport | None = None
    error: str | None = None
    tier: str = ""
    notes: list = field(default_factory=list)


def plan(job: Job) -> tuple[str, str, int, int, float]:
    model = budget.QUALITY[job.quality]
    w, h = prompt_mod.ASPECTS[job.aspect]
    text = prompt_mod.build_prompt(job.subject, job.style, job.raw)
    if budget.MODELS[model].provider == "gemini" and job.aspect != "1:1":
        text += f" Compose the image as a {job.aspect} frame."  # Gemini hat hier keine feste Groessenangabe
    cost = budget.estimate_neurons(model, w, h, n_inputs=len(job.input_images))
    return text, model, w, h, cost


def run(job: Job, provider: Provider, ledger: budget.Ledger | None = None,
        out_base: Path | None = None) -> Outcome:
    ledger = ledger or budget.Ledger()
    text, model, w, h, cost = plan(job)
    ledger.check(cost)  # wirft BudgetExceeded, bevor irgendetwas erzeugt wird
    try:
        res = provider.generate(GenerationRequest(text, model, w, h, input_images=job.input_images))
    except QuotaExceeded as e:
        # Cloudflare meldet das Gratiskontingent als aufgebraucht: Ledger auf Limit setzen.
        ledger.record(ledger.remaining(), model, job.project, "quota-exceeded")
        return Outcome(None, text, model, 0.0, error=str(e))
    ledger.record(cost, model, job.project, job.slug or job.subject[:40])
    known = _known_hashes(job.project, out_base)
    report = qa.check(res.image, known_hashes=known)
    meta = {"subject": job.subject, "prompt": text, "model": model, "size": [w, h], "style": job.style,
            "aspect": job.aspect, "neurons_estimate": round(cost, 1), "qa": {
                "passed": report.passed, "issues": report.issues, **report.metrics}}
    path = storage.save(res.image, job.project, job.slug or job.subject, meta, out_base)
    return Outcome(path, text, model, cost, report)


def _known_hashes(project: str, base: Path | None) -> list[int]:
    import json
    d = (base or storage.config.output_dir()) / storage.slugify(project, 60)
    hashes = []
    for f in d.glob("*/*.json") if d.exists() else []:
        try:
            hashes.append(int(json.loads(f.read_text())["qa"]["ahash"]))
        except (KeyError, ValueError, json.JSONDecodeError):
            pass
    return hashes


def run_with_fallback(job: Job, get_provider=None, ledgers: dict | None = None,
                      out_base: Path | None = None) -> Outcome:
    """Fuehrt den Job aus; bei erreichtem Limit oder Kontingent weicht er auf die naechste Stufe aus.
    Anbieter ohne Schluessel oder mit Fehler werden in der Ausweichkette uebersprungen."""
    from dataclasses import replace
    from .providers import ProviderError, get_provider as default_get
    get_provider = get_provider or default_get
    ledgers = {} if ledgers is None else ledgers
    tiers = [job.quality] + (budget.FALLBACKS.get(job.quality, []) if job.fallback else [])
    notes: list[str] = []
    for i, tier in enumerate(tiers):
        last = i == len(tiers) - 1
        prov_name = budget.MODELS[budget.QUALITY[tier]].provider
        ledger = ledgers.setdefault(prov_name, budget.ledger_for(prov_name))
        try:
            o = run(replace(job, quality=tier), get_provider(prov_name), ledger, out_base)
        except (budget.BudgetExceeded, ProviderError) as e:
            notes.append(f"{tier}: {e}")
            if last:
                raise
            continue
        if o.error:
            notes.append(f"{tier}: {o.error}")
            if last:
                o.notes, o.tier = notes, tier
                return o
            continue
        o.tier, o.notes = tier, notes
        return o
    raise RuntimeError("unreachable")
