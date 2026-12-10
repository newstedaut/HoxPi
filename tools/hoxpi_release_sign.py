#!/usr/bin/env python3
"""Betreuer-Werkzeug: ein HoxPi-Release fuer das Selbstupdate unterschreiben.

  python tools/hoxpi_release_sign.py PAKET.tar.gz VERSION SCHLUESSELDATEI [--von-hand]

Schreibt hoxpi-<VERSION>.sig2.json (Installationen ab 1.4) und hoxpi-<VERSION>.sig.json
(Installationen vor 1.4, immer "von Hand") neben das Paket. Der Projektschluessel bleibt auf dem Rechner
des Betreuers und kommt nie ins Repo. --von-hand: Version wird angezeigt, aber nicht von selbst
eingespielt (wenn das Update neue Pakete, Dienste oder install.sh braucht).
"""
import hashlib
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hoxpi_autoupdate as A   # noqa: E402
import hoxpi_schwarm as S      # noqa: E402


TEXT_SUFFIX = (".py", ".sh", ".json", ".service", ".timer", ".conf", ".yml", ".yaml", ".md", ".txt", ".html", "VERSION")


def windows_line_endings(data):
    """Textdateien im Paket, die CRLF enthalten. git archive wandelt unter Windows (core.autocrlf)
    die Zeilenenden um; ein solches Paket ersetzt beim Selbstupdate jede Datei und macht Shell-Skripte unbrauchbar."""
    import io
    import tarfile
    bad = []
    try:
        with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as t:
            for m in t:
                if m.isfile() and m.name.endswith(TEXT_SUFFIX) and b"\r\n" in t.extractfile(m).read():
                    bad.append(m.name)
    except tarfile.TarError:
        return []          # kein Tar-Archiv: das faellt bei der Pruefung im Updater auf, nicht hier
    return bad


def sign(tar_path, version, key, created=None, auto=True):
    with open(tar_path, "rb") as f:
        data = f.read()
    if not A.VERSION_RE.match(version) or not 0 < len(data) <= A.MAX_TAR:
        raise ValueError("Version oder Paketgroesse ungueltig")
    crlf = windows_line_endings(data)
    if crlf:
        raise ValueError("Paket enthaelt Windows-Zeilenenden (%d Dateien, z. B. %s) - mit "
                         "'git -c core.autocrlf=false archive ...' neu bauen" % (len(crlf), crlf[0]))
    created = int(created or time.time())
    sha = hashlib.sha256(data).hexdigest()
    sig = S.schnorr_sign(A.release_digest(version, sha, len(data), created, auto), key, os.urandom(32)).hex()
    return {"version": version, "sha256": sha, "size": len(data), "created": created, "auto": auto, "sig": sig}


def main(argv):
    args = [a for a in argv if not a.startswith("--")]
    if len(args) != 3:
        print(__doc__)
        return 1
    key = S.load_key(args[2], create=False)
    if not key:
        print("Schluesseldatei nicht lesbar")
        return 1
    if S.pubkey_gen(key).hex() != A.PROJECT_PUB:
        print("Das ist nicht der Projektschluessel")
        return 1
    # two signature sheets over the same package:
    #   .sig2.json  read by installations in the standard layout (1.4+), auto as requested
    #   .sig.json   read by installations from before 1.4, always "by hand" - they need install.sh
    base = os.path.dirname(os.path.abspath(args[0]))
    for suffix, auto in ((A.SIG_SUFFIX, "--von-hand" not in argv), (".sig.json", False)):
        doc = sign(args[0], args[1], key, auto=auto)
        A.check_sig(doc, args[1], time.time())
        out = os.path.join(base, "hoxpi-%s%s" % (args[1], suffix))
        with open(out, "w", encoding="utf-8") as f:
            json.dump(doc, f)
        print(out)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
