"""Issue #4: a fresh install must not write anything to the heating system.
The setpoint-state guard and the keepalive only act on an explicit "enabled": true,
and the guard has no built-in register defaults."""
import importlib.util, json, os, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _load_guard(home, monkeypatch):
    monkeypatch.setenv("HOXPI_HOME", str(home))
    spec = importlib.util.spec_from_file_location("sz", ROOT / "watch" / "hoval_sollzustand.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_example_files_ship_off():
    feats = json.loads((ROOT / "hoxpi-features.example.json").read_text(encoding="utf-8"))
    assert feats["sollzustand"]["enabled"] is False
    assert feats["keepalive"]["enabled"] is False
    cfg = json.loads((ROOT / "watch" / "hoxpi-sollzustand.example.json").read_text(encoding="utf-8"))
    assert cfg["register"] == {}


def test_guard_off_without_features_file(tmp_path, monkeypatch):
    mod = _load_guard(tmp_path, monkeypatch)
    assert mod.feature_enabled() is False
    called = []
    monkeypatch.setattr(mod.socket, "create_connection", lambda *a, **k: called.append(1))
    assert mod.main() == 0 and not called


def test_guard_no_defaults_when_config_missing_or_empty(tmp_path, monkeypatch):
    (tmp_path / "hoxpi-features.json").write_text('{"sollzustand": {"enabled": true}}')
    mod = _load_guard(tmp_path, monkeypatch)
    called = []
    monkeypatch.setattr(mod.socket, "create_connection", lambda *a, **k: called.append(1))
    assert mod.main() == 1 and not called            # missing config: logged, nothing written
    (tmp_path / "hoxpi-sollzustand.json").write_text('{"register": {}}')
    assert mod.main() == 0 and not called            # empty register list: nothing to do
    (tmp_path / "hoxpi-sollzustand.json").write_text('not json')
    assert mod.main() == 1 and not called


def test_keepalive_off_without_explicit_true(tmp_path):
    env = dict(os.environ, HOXPI_HOME=str(tmp_path))
    for content in (None, '{}', '{"keepalive": {}}', 'broken'):
        f = tmp_path / "hoxpi-features.json"
        if content is None:
            f.unlink(missing_ok=True)
        else:
            f.write_text(content)
        r = subprocess.run([sys.executable, str(ROOT / "keepalive" / "hoval_keepalive.py")],
                           env=env, capture_output=True, text=True, timeout=20)
        assert r.returncode == 0 and "deaktiviert" in r.stdout, (content, r.stdout, r.stderr)


def test_guard_runs_when_explicitly_enabled_and_configured(tmp_path, monkeypatch):
    (tmp_path / "hoxpi-features.json").write_text('{"sollzustand": {"enabled": true}}')
    (tmp_path / "hoxpi-sollzustand.json").write_text('{"register": {"1561": 1}}')
    mod = _load_guard(tmp_path, monkeypatch)
    called = []
    def fake(*a, **k):
        called.append(1); raise OSError("no bridge in test")
    monkeypatch.setattr(mod.socket, "create_connection", fake)
    assert mod.main() == 1 and called == [1]         # it tried to reach the bridge


def test_guard_logs_config_error_only_once(tmp_path, monkeypatch):
    (tmp_path / "hoxpi-features.json").write_text('{"sollzustand": {"enabled": true}}')
    mod = _load_guard(tmp_path, monkeypatch)
    mod.main(); mod.main(); mod.main()
    assert len((tmp_path / "sollzustand.log").read_text(encoding="utf-8").splitlines()) == 1
