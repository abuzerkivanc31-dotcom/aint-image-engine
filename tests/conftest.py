import base64
import io

import numpy as np
import pytest
from PIL import Image


def make_png(seed: int = 0, size=(256, 256)) -> bytes:
    rng = np.random.default_rng(seed)
    arr = rng.integers(0, 255, (size[1], size[0], 3), dtype=np.uint8)
    buf = io.BytesIO()
    Image.fromarray(arr).save(buf, "PNG")
    return buf.getvalue()


class FakeResponse:
    def __init__(self, payload=None, status=200, headers=None, content=b""):
        self._payload, self.status_code = payload, status
        self.headers = headers or {"content-type": "application/json"}
        self.content, self.text = content, str(payload)

    def json(self):
        if self._payload is None:
            raise ValueError("no json")
        return self._payload


class FakeSession:
    """Ersetzt requests.Session. Zeichnet Aufrufe auf."""

    def __init__(self, image: bytes | None = None, error: dict | None = None, status=200):
        self.calls, self.image, self.error, self.status = [], image or make_png(1), error, status

    def post(self, url, **kw):
        self.calls.append(("POST", url, kw))
        if self.error:
            return FakeResponse({"success": False, "errors": [self.error], "result": None}, self.status)
        return FakeResponse({"success": True, "errors": [],
                             "result": {"image": base64.b64encode(self.image).decode()}})

    def get(self, url, **kw):
        self.calls.append(("GET", url, kw))
        return FakeResponse({"success": True, "result": [{"id": "acc123456"}]})


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("AINT_IMG_HOME", str(tmp_path / "home"))
    monkeypatch.setenv("AINT_IMG_OUT", str(tmp_path / "out"))
    monkeypatch.setenv("CLOUDFLARE_ACCOUNT_ID", "acc123456")
    monkeypatch.delenv("CLOUDFLARE_API_TOKEN", raising=False)
    return tmp_path
