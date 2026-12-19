# Contributing to HoxPi

Thanks for helping. HoxPi talks to a real heating system, so the rules below are mostly about not breaking anyone's heating.
Start with [ARCHITECTURE.md](ARCHITECTURE.md) – it shows the components, the data flow and write safeguards.

## Before you change code

- **Security problems:** do not open a public issue – use *Security → Report a vulnerability* (see [SECURITY.md](SECURITY.md)).
- **Bigger changes:** open an issue first and describe the idea; small fixes can go straight to a pull request.
- **Modbus writes** must go through the bridge (`bridge/hoval_bridge.py`, whitelist + value range + rate limit + cold cache).
  The existing optional panel writes directly to CAN and has its own safeguards. Do not add another write path, and keep every new writing feature **off by default**.
- **Paths** come from `common/hoxpi_paths.py` only. No hard-coded `/home/...`, `/opt/...` or `/etc/...` in other files.
- **New files that get installed** must be added to `install.sh` and `update-manifest.json`.

## Checks (the same as CI)

```bash
pip install pytest pyflakes python-can pymodbus "mcp>=1.12,<2"
python -m compileall -q bridge mcp dashboard exporter mqtt panel tools watch keepalive
python -m pyflakes bridge mcp dashboard exporter mqtt panel tools watch keepalive
bash -n install.sh backup/hoxpi_backup.sh
python -m pytest -q tests
```

CI runs these (`.github/workflows/tests.yml`) and a real installation on Debian – fresh install and upgrade (`.github/workflows/install.yml`).
For code changes, both workflows must be green before merging. Changes limited to these Markdown files do not trigger either workflow. If the install test fails, that is a bug in the product, not in the test.

## Pull requests

- One topic per pull request, small enough to read in one sitting.
- Refactoring and behaviour changes go in **separate** pull requests; a refactoring must not change behaviour.
- New or changed logic comes with a test in `tests/`. Tests must run without a CAN bus or a heating system.
- If you change functions, pages, paths or names, update the user-facing texts in the same pull request:
  README, INSTALL.md, `docs/` and the dashboard pages.
- Describe what you tested and what you could not test (e.g. "not tested on a live system").

## Style

- Python 3, standard library first; new dependencies only with a good reason (they also have to work in `install.sh`).
- Comments may be German or English; user-facing texts exist in both where the page is bilingual.
- No personal data in code, commits or examples: use example IP addresses such as `192.168.1.50`, no names, no locations.

## Releases

The maintainer tags releases (`VERSION`, `v1.x`). Installations update through `install.sh --yes` or the signed self-update.
