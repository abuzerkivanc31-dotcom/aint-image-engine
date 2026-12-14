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


@dataclass
class Outcome:
    path: Path | None
    prompt: str
    model: str
    neurons: float
    qa: qa.QAReport | None = None
    error: str | None = None


def plan(job: Job) -> tuple[str, str, int, int, float]:
    model = budget.QUALITY[job.quality]
    w, h = prompt_mod.ASPECTS[job.aspect]
    text = prompt_mod.build_prompt(job.subject, job.style, job.raw)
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
