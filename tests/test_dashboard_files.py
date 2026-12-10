"""Files the dashboard rewrites must stay readable for the service user.

The dashboard runs as root and replaces settings atomically (temp file + rename).
A temp file from mkstemp has mode 600; without restoring the mode, the cron jobs
of the service user (keepalive, guard, watch) could no longer read features.json
after the first click on a feature switch.
"""
import os, stat, sys
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, "dashboard"), os.path.join(ROOT, "common")]


def _mode(p):
    return stat.S_IMODE(os.stat(p).st_mode)


def test_tmpfile_takes_over_the_mode_of_an_existing_target(tmp_path):
    hs = pytest.importorskip("hoval_status")
    target = tmp_path / "features.json"
    target.write_text("{}")
    os.chmod(target, 0o664)
    tmp = hs._tmpfile(str(target))
    assert _mode(tmp) == 0o664
    os.chmod(target, 0o640)
    assert _mode(hs._tmpfile(str(target))) == 0o640


def test_tmpfile_for_a_new_target_is_group_writable_and_not_world_writable(tmp_path):
    hs = pytest.importorskip("hoval_status")
    assert _mode(hs._tmpfile(str(tmp_path / "neu.json"))) == 0o664
