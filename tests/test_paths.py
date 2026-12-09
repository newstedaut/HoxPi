"""Issue #6: one module knows every path; standard (FHS) layout and the layout from before 1.4."""
import importlib.util, json, os, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "common"))
import hoxpi_paths as HP


def test_resolution_order():
    r = HP.resolve
    assert r({"HOXPI_HOME": "/srv/x/"}, {}, False) == ("legacy", "/srv/x")          # explicit home wins
    assert r({"HOXPI_ROOT": "/img"}, {}, False) == ("fhs", "/img")
    assert r({}, {"HOXPI_LAYOUT": "fhs", "HOXPI_HOME": "/home/pi"}, False) == ("fhs", "")
    assert r({}, {"HOXPI_HOME": "/home/pi"}, True) == ("legacy", "/home/pi")       # install older than 1.4
    assert r({}, {}, True) == ("fhs", "")
    assert r({}, {}, False) == ("legacy", "/home/admin")


def test_both_layouts_have_the_same_names_and_standard_dirs():
    fhs, old = HP.layout("fhs", ""), HP.layout("legacy", "/home/pi")
    assert set(fhs) == set(old)
    assert fhs["FEATURES"] == "/etc/hoxpi/features.json" and old["FEATURES"] == "/home/pi/hoxpi-features.json"
    for k, v in fhs.items():
        if k in ("LAYOUT",):
            continue
        assert v.startswith(("/opt/hoxpi", "/etc/hoxpi", "/var/lib/hoxpi", "/var/log/hoxpi", "/var/backups/hoxpi")), (k, v)
    secrets_and_config = ("FEATURES", "SOLL_CFG", "WHITELIST", "AUTH", "WATCH_CFG", "MCP_CFG", "PANEL_CFG")
    assert all(fhs[k].startswith("/etc/hoxpi/") for k in secrets_and_config)
    assert not any(v.startswith("/opt/hoxpi") for k, v in fhs.items() if k not in ("CODE", "VERSION_F", "ASSISTENT_HTML"))


def test_no_script_carries_its_own_path_logic():
    for f in list(ROOT.glob("*/*.py")):
        if f.parent.name in ("tests", "common", "wissen") or "wissen" in f.parts:
            continue
        src = f.read_text(encoding="utf-8")
        assert "def _hoxpi_home" not in src, f
        assert "/home/admin" not in src, f


def test_guard_and_keepalive_work_in_the_standard_layout(tmp_path):
    etc = tmp_path / "etc" / "hoxpi"; etc.mkdir(parents=True)
    (tmp_path / "var" / "log" / "hoxpi").mkdir(parents=True); (tmp_path / "var" / "lib" / "hoxpi").mkdir(parents=True)
    env = {k: v for k, v in os.environ.items() if k != "HOXPI_HOME"}
    env["HOXPI_ROOT"] = str(tmp_path)
    r = subprocess.run([sys.executable, str(ROOT / "keepalive" / "hoval_keepalive.py")], env=env, capture_output=True, text=True, timeout=20)
    assert r.returncode == 0 and "deaktiviert" in r.stdout                      # no features.json -> off
    (etc / "features.json").write_text('{"sollzustand": {"enabled": true}}')
    r = subprocess.run([sys.executable, str(ROOT / "watch" / "hoval_sollzustand.py")], env=env, capture_output=True, text=True, timeout=20)
    assert r.returncode == 1                                                    # enabled, but no config -> logged, no write
    log = (tmp_path / "var" / "log" / "hoxpi" / "sollzustand.log").read_text(encoding="utf-8")
    assert str(etc / "sollzustand.json") in log


def test_manifest_targets_exist_in_install_script():
    man = json.loads((ROOT / "update-manifest.json").read_text(encoding="utf-8"))
    inst = (ROOT / "install.sh").read_text(encoding="utf-8")
    for e in man["files"]:
        assert e["dst"].startswith("/opt/hoxpi/") and (ROOT / e["src"]).is_file(), e
        assert os.path.basename(e["src"]) in inst, "install.sh does not install " + e["src"]
