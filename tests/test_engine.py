import json

import pytest

from aint_img import budget, cli, engine, prompt, qa
from aint_img.providers import CloudflareProvider, GenerationRequest, ProviderError, QuotaExceeded
from conftest import FakeSession, make_png


# ---------- Prompt ----------
def test_prompt_strips_hype_and_adds_documentary_recipe():
    p = prompt.build_prompt("a stunning, breathtaking 8k masterpiece go-kart hall", "foto")
    low = p.lower()
    for bad in ("stunning", "breathtaking", "8k", "masterpiece"):
        assert bad not in low
    assert "documentary" in low and "go-kart hall" in low and "film grain" in low


def test_prompt_raw_untouched_and_unknown_style():
    assert prompt.build_prompt("exact text", raw=True) == "exact text"
    with pytest.raises(ValueError):
        prompt.build_prompt("x", "nope")


# ---------- Budget ----------
def test_estimates_match_price_page():
    assert budget.estimate_neurons("flux-2-klein-4b", 1024, 1024) == pytest.approx(26.05 * 4)
    assert budget.estimate_neurons("flux-2-klein-9b", 1024, 1024) == pytest.approx(1363.64)
    assert budget.estimate_neurons("flux-2-klein-9b", 1344, 768) == pytest.approx(1363.64)  # < 1 MP
    assert budget.estimate_neurons("flux-1-schnell", 1024, 1024, steps=4) == pytest.approx(4.8 * 4 + 9.6 * 4)


def test_ledger_blocks_before_exceeding(home):
    led = budget.Ledger(cap=100)
    led.record(90, "m", "p")
    assert led.remaining() == 10
    with pytest.raises(budget.BudgetExceeded):
        led.check(11)
    led.check(10)


# ---------- Provider ----------
def test_cloudflare_multipart_for_flux2_and_json_for_schnell(home):
    s = FakeSession()
    p = CloudflareProvider(token="t", session=s)
    p.generate(GenerationRequest("hello", "flux-2-klein-4b", 1024, 1024))
    _, url, kw = s.calls[-1]
    assert url.endswith("/accounts/acc123456/ai/run/@cf/black-forest-labs/flux-2-klein-4b")
    assert "files" in kw and "json" not in kw and kw["headers"]["Authorization"] == "Bearer t"
    p.generate(GenerationRequest("hello", "flux-1-schnell"))
    assert s.calls[-1][2]["json"] == {"prompt": "hello", "steps": 4}


def test_cloudflare_edit_sends_input_images(home):
    s = FakeSession()
    CloudflareProvider(token="t", session=s).generate(
        GenerationRequest("edit", "flux-2-klein-4b", input_images=[make_png(1), make_png(2)]))
    assert {"input_image_0", "input_image_1"} <= set(s.calls[-1][2]["files"])


def test_account_autodiscovery_and_placeholder_token(home, monkeypatch):
    monkeypatch.delenv("CLOUDFLARE_ACCOUNT_ID")
    s = FakeSession()
    p = CloudflareProvider(session=s)
    assert p.account_id() == "acc123456"
    assert p.headers["Authorization"] == "Bearer proxy-injected"


def test_quota_error_is_recognised(home):
    s = FakeSession(error={"code": 4006, "message": "you have used up your daily free allocation of 10,000 neurons"},
                    status=429)
    with pytest.raises(QuotaExceeded):
        CloudflareProvider(token="t", session=s).generate(GenerationRequest("x", "flux-2-klein-4b"))


def test_other_errors_raise_provider_error(home):
    s = FakeSession(error={"code": 1000, "message": "boom"}, status=500)
    with pytest.raises(ProviderError):
        CloudflareProvider(token="t", session=s).generate(GenerationRequest("x", "flux-2-klein-4b"))


# ---------- Engine ----------
def test_run_saves_image_metadata_and_ledger(home):
    prov = CloudflareProvider(token="t", session=FakeSession())
    led = budget.Ledger(cap=1000)
    o = engine.run(engine.Job("indoor kart track", project="Raceland", slug="hero"), prov, led)
    assert o.path.exists() and o.path.suffix == ".jpg"
    meta = json.loads(o.path.with_suffix(".json").read_text())
    assert meta["model"] == "flux-2-klein-4b" and "documentary" in meta["prompt"].lower()
    assert led.used_today() == pytest.approx(o.neurons)


def test_run_refuses_over_budget_without_calling_api(home):
    s = FakeSession()
    led = budget.Ledger(cap=10)
    with pytest.raises(budget.BudgetExceeded):
        engine.run(engine.Job("x"), CloudflareProvider(token="t", session=s), led)
    assert s.calls == []


def test_quota_response_locks_ledger(home):
    s = FakeSession(error={"message": "daily free allocation used"}, status=429)
    led = budget.Ledger(cap=1000)
    o = engine.run(engine.Job("x"), CloudflareProvider(token="t", session=s), led)
    assert o.error and o.path is None and led.remaining() == 0


def test_duplicate_detection(home):
    prov = CloudflareProvider(token="t", session=FakeSession(image=make_png(5, (1024, 1024))))
    led = budget.Ledger(cap=1000)
    first = engine.run(engine.Job("a", project="P"), prov, led)
    second = engine.run(engine.Job("b", project="P"), prov, led)
    assert first.qa.passed
    assert any("identisch" in i for i in second.qa.issues)


def test_qa_flags_small_and_flat_images():
    from PIL import Image
    import io
    buf = io.BytesIO()
    Image.new("RGB", (200, 200), (128, 128, 128)).save(buf, "PNG")
    r = qa.check(buf.getvalue())
    assert not r.passed and any("Aufloesung" in i for i in r.issues) and any("unscharf" in i for i in r.issues)


# ---------- CLI ----------
def test_cli_dry_run_makes_no_calls_and_reports_cost(home, capsys):
    assert cli.main(["generate", "old garage interior", "--dry-run", "--json", "--aspect", "16:9"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["dry_run"] and out["jobs"][0]["size"] == [1344, 768] and out["total_neurons"] > 0


def test_cli_series_dry_run(home, capsys, tmp_path):
    plan = tmp_path / "plan.json"
    plan.write_text(json.dumps({"project": "Raceland", "shots": [
        {"slug": "a", "subject": "track"}, {"slug": "b", "subject": "karts", "quality": "best"}]}))
    assert cli.main(["series", str(plan), "--dry-run", "--json"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert [j["model"] for j in out["jobs"]] == ["flux-2-klein-4b", "flux-2-klein-9b"]


def test_cli_blocks_when_over_budget(home, capsys, monkeypatch):
    monkeypatch.setenv("AINT_IMG_DAILY_CAP", "50")
    assert cli.main(["generate", "x", "--quality", "best", "--no-fallback"]) == 3
    assert "STOPP" in capsys.readouterr().out


def test_install_skill_is_idempotent(tmp_path):
    ch = tmp_path / "claude"
    (ch).mkdir()
    (ch / "CLAUDE.md").write_text("# Meine Regeln\n")
    for _ in range(2):
        assert cli.main(["install-skill", "--claude-home", str(ch)]) == 0
    md = (ch / "CLAUDE.md").read_text()
    assert md.count("aint-img:start") == 1 and "# Meine Regeln" in md
    assert (ch / "skills" / "bild-erstellen" / "SKILL.md").exists()


# ---------- Plugin-Paket ----------
def test_plugin_files_are_valid():
    import pathlib
    root = pathlib.Path(__file__).resolve().parents[1]
    plugin = json.loads((root / ".claude-plugin" / "plugin.json").read_text())
    market = json.loads((root / ".claude-plugin" / "marketplace.json").read_text())
    hooks = json.loads((root / "hooks" / "hooks.json").read_text())
    assert plugin["name"] == "aint-image-engine"
    assert market["plugins"][0]["name"] == plugin["name"] and market["plugins"][0]["source"] == "./"
    assert hooks["hooks"]["SessionStart"][0]["hooks"][0]["command"].count("CLAUDE_PLUGIN_ROOT") == 1
    skill = (root / "skills" / "bild-erstellen" / "SKILL.md").read_text()
    assert skill.startswith("---\nname: bild-erstellen\ndescription:")


def test_session_start_hook_never_fails_and_prints_rule():
    import pathlib, subprocess
    root = pathlib.Path(__file__).resolve().parents[1]
    r = subprocess.run(["bash", str(root / "hooks" / "session-start.sh")], capture_output=True, text=True,
                       env={"PATH": "/usr/bin:/bin:/usr/local/bin", "CLAUDE_PLUGIN_ROOT": str(root)})
    assert r.returncode == 0 and "bild-erstellen" in r.stdout


# ---------- Leonardo-Modelle ----------
def test_leonardo_estimates_and_request_shape(home):
    assert budget.estimate_neurons("leonardo-phoenix", 1024, 1024) == pytest.approx(530 * 4 + 10 * 20)
    assert budget.estimate_neurons("leonardo-lucid", 1024, 1024, steps=10) == pytest.approx(636 * 4 + 120)
    s = FakeSession()
    CloudflareProvider(token="t", session=s).generate(GenerationRequest("sign", "leonardo-phoenix", 1024, 768))
    _, url, kw = s.calls[-1]
    assert url.endswith("/ai/run/@cf/leonardo/phoenix-1.0")
    assert kw["json"] == {"prompt": "sign", "width": 1024, "height": 768, "num_steps": 20}
    CloudflareProvider(token="t", session=s).generate(GenerationRequest("mock", "leonardo-lucid"))
    assert s.calls[-1][2]["json"]["steps"] == 20 and "num_steps" not in s.calls[-1][2]["json"]


def test_cli_text_quality_dry_run(home, capsys):
    assert cli.main(["generate", "sign", "--quality", "text", "--dry-run", "--json"]) == 0
    j = json.loads(capsys.readouterr().out)["jobs"][0]
    assert j["model"] == "leonardo-phoenix" and j["neurons"] > 2000


# ---------- Gemini + Ausweichkette ----------
import base64 as _b64
from conftest import FakeResponse
from aint_img.providers import GeminiProvider


class GeminiSession:
    def __init__(self, status=200, payload=None, image=None):
        self.calls, self.status = [], status
        img = _b64.b64encode(image or make_png(3, (1024, 1024))).decode()
        self.payload = payload if payload is not None else {"data": [{"b64_json": img}], "model": "m"}

    def post(self, url, **kw):
        self.calls.append((url, kw))
        return FakeResponse(self.payload, self.status)


def test_gemini_request_shape_and_parse(home):
    s = GeminiSession()
    res = GeminiProvider(key="k", session=s).generate(GenerationRequest("hello", "gemini-flash-image"))
    url, kw = s.calls[0]
    assert url == "https://generativelanguage.googleapis.com/v1beta/openai/images/generations"
    assert kw["headers"]["Authorization"] == "Bearer k"
    assert kw["json"] == {"model": "gemini-2.5-flash-image", "prompt": "hello", "n": 1, "response_format": "b64_json"}
    assert res.image[:4] == b"\x89PNG"


def test_gemini_errors(home):
    with pytest.raises(QuotaExceeded):
        GeminiProvider(key="k", session=GeminiSession(429, {"error": {"status": "RESOURCE_EXHAUSTED", "message": "quota"}})) \
            .generate(GenerationRequest("x", "gemini-flash-image"))
    with pytest.raises(ProviderError):
        GeminiProvider(key="k", session=GeminiSession(400, [{"error": {"message": "API key not valid"}}])) \
            .generate(GenerationRequest("x", "gemini-flash-image"))
    with pytest.raises(ProviderError):
        GeminiProvider(key="k", session=GeminiSession(200, {"data": []})).generate(GenerationRequest("x", "gemini-flash-image"))
    with pytest.raises(ProviderError):  # Bearbeitung nicht verfuegbar
        GeminiProvider(key="k", session=GeminiSession()).generate(
            GenerationRequest("x", "gemini-flash-image", input_images=[make_png(1)]))


def _factory(cf_session, gem_session):
    def get(name):
        return CloudflareProvider(token="t", session=cf_session) if name == "cloudflare" else \
            GeminiProvider(key="k", session=gem_session)
    return get


def test_fallback_to_gemini_when_cloudflare_quota_gone(home):
    cf = FakeSession(error={"message": "daily free allocation used"}, status=429)
    gem = GeminiSession()
    o = engine.run_with_fallback(engine.Job("kart track", project="P"), _factory(cf, gem))
    assert o.tier == "gemini" and o.path.exists() and any("fast" in n for n in o.notes)
    assert len(gem.calls) == 1 and budget.ledger_for("gemini").used_today() == 1


def test_fallback_skips_gemini_without_valid_key(home):
    cf = FakeSession(image=make_png(9, (1024, 1024)))
    bad = GeminiSession(400, {"error": {"message": "API key not valid"}})
    # gemini zuerst angefragt, Schluessel ungueltig -> weiter zu fast (Cloudflare)
    o = engine.run_with_fallback(engine.Job("x", project="P", quality="gemini"), _factory(cf, bad))
    assert o.tier == "fast" and any("gemini" in n for n in o.notes)


def test_no_fallback_raises_on_budget(home, monkeypatch):
    monkeypatch.setenv("AINT_IMG_DAILY_CAP", "1")
    with pytest.raises(budget.BudgetExceeded):
        engine.run_with_fallback(engine.Job("x", fallback=False), _factory(FakeSession(), GeminiSession()))


def test_gemini_aspect_hint_in_prompt(home):
    text, model, *_ = engine.plan(engine.Job("x", quality="gemini", aspect="16:9"))
    assert model == "gemini-flash-image" and "16:9" in text
