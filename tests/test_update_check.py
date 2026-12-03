import json, os, sys, urllib.request
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))
import hoxpi_update_check as uc


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    monkeypatch.setattr(uc, "FEATURES", str(tmp_path / "f.json"))
    monkeypatch.setattr(uc, "VERSION_FILE", str(tmp_path / "v"))
    monkeypatch.setattr(uc, "OUT", str(tmp_path / "out.json"))
    def no_network(*a, **k):
        raise AssertionError("Test darf nicht ins Netz")
    monkeypatch.setattr(urllib.request, "urlopen", no_network)
    return tmp_path


def test_default_is_on_and_explicit_false_turns_off(home):
    assert uc.enabled(uc.FEATURES) is True
    (home / "f.json").write_text(json.dumps({"update_check": {"enabled": False}}))
    assert uc.enabled(uc.FEATURES) is False
    (home / "f.json").write_text("{kaputt")
    assert uc.enabled(uc.FEATURES) is True


def test_disabled_does_not_touch_the_network(home):
    (home / "f.json").write_text(json.dumps({"update_check": {"enabled": False}}))
    calls = []
    assert uc.check(lambda: calls.append(1)) == {"enabled": False} and calls == []


@pytest.mark.parametrize("latest,cur,exp", [("1.2.0", "1.1", True), ("1.2", "1.2.0", False),
                                            ("1.10.0", "1.9.9", True), ("1.2.0", None, False)])
def test_newer(latest, cur, exp):
    assert uc.newer(latest, cur) is exp


def test_check_reports_update(home):
    (home / "v").write_text("1.1\n")
    r = uc.check(lambda: ("1.2.0", "https://github.com/newstedaut/HoxPi/releases/tag/v1.2"), now=5)
    assert r == {"enabled": True, "checked": 5, "installed": "1.1", "latest": "1.2.0",
                 "url": "https://github.com/newstedaut/HoxPi/releases/tag/v1.2", "update_available": True}


def test_offline_is_only_noted(home):
    def boom():
        raise OSError("offline")
    r = uc.check(boom)
    assert r["error"] == "OSError" and "update_available" not in r


class Resp:
    def __init__(self, body): self.body = body
    def read(self, n): return self.body[:n]
    def __enter__(self): return self
    def __exit__(self, *a): return False


@pytest.mark.parametrize("body,ok", [
    (b'{"version":"1.2.0","url":"https://github.com/newstedaut/HoxPi/releases/tag/v1.2"}', True),
    (b'{"version":"1.2.0; rm -rf /"}', False),
    (b'{"version":"1.2.0","url":"https://evil.example/x"}', True),   # fremder Link wird ersetzt
    (b'x' * 5000, False),
])
def test_fetch_validates(monkeypatch, body, ok):
    monkeypatch.setattr(urllib.request, "urlopen", lambda req, timeout: Resp(body))
    if ok:
        v, link = uc.fetch()
        assert v == "1.2.0" and link.startswith(uc.URL_PREFIX)
    else:
        with pytest.raises(ValueError):
            uc.fetch()


def test_dashboard_banner(tmp_path, monkeypatch):
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "dashboard"))
    hs = pytest.importorskip("hoval_status")
    f = tmp_path / "u.json"
    monkeypatch.setattr(hs, "UPDATE_F", str(f))
    assert hs.update_banner() == ""
    f.write_text(json.dumps({"update_available": True, "latest": "1.2.0", "installed": "1.1",
                             "url": "javascript:alert(1)"}))
    b = hs.update_banner()
    assert "1.2.0" in b and "javascript" not in b and "https://github.com/newstedaut/HoxPi/releases/latest" in b
    f.write_text(json.dumps({"update_available": True, "latest": "<script>", "installed": "1.1"}))
    assert "<script>" not in hs.update_banner()
