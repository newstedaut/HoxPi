# Automatische Updates / Automatic updates

**English summary below.**

HoxPi kann sich selbst aktuell halten. Der Installer fragt danach; später schaltbar im Dashboard
unter *Sicherheit → Funktionen → Automatische Updates*.

## Ablauf (einmal am Tag, als root)

1. `latest.json` vom GitHub-Release nennt die neueste Version (derselbe Abruf wie beim Update-Hinweis).
2. Zur Version gehört `hoxpi-<Version>.sig.json`: Größe, SHA-256 und Zeitpunkt des Pakets,
   **unterschrieben mit dem Projektschlüssel**. Der geheime Schlüssel liegt nicht bei GitHub.
   Wer nur das GitHub-Konto übernimmt, kann deshalb keinen Code auf die Anlagen bringen.
3. Das Paket `hoxpi-<Version>.tar.gz` muss genau zur Signatur passen.
4. **Wartezeit:** Eingespielt wird erst, wenn die Version 3 Tage alt ist
   (`"auto_update": {"enabled": true, "delay_days": 3}`, 0 bis 30). Ein fehlerhaftes Release kann
   so zurückgezogen werden, bevor es die meisten erreicht.
5. Ersetzt werden nur Programmdateien, die es auf dem Pi schon gibt (Liste: `update-manifest.json`).
   Einstellungen (`whitelist.json`, `hoxpi-features.json`, `config.json` …), Registerlisten und
   Dienste-Definitionen bleiben unberührt. Was du nicht installiert hast, wird nicht installiert.
6. Die betroffenen Dienste werden neu gestartet und geprüft (laufen sie stabil, schreibt die Bridge
   wieder ihren Zustand?). **Wenn nicht, werden alle Dateien zurückgespielt** und diese Version wird
   nicht noch einmal versucht.

## Grenzen

- Versionen, die neue Pakete, neue Dienste oder `install.sh` brauchen, sind als „von Hand“
  markiert. Dann zeigt das Dashboard nur den Hinweis: `git pull`, `sudo bash install.sh`.
- Während des Updates sind die betroffenen Dienste für einige Sekunden weg (Modbus, Dashboard).
- Die Kopien der ersetzten Dateien liegen unter `/var/lib/hoxpi-autoupdate/rueckweg-<Version>/`.

## Selbst nachsehen

```
sudo python3 /usr/local/lib/hoxpi/hoxpi_autoupdate.py --check    # was würde passieren (ändert nichts)
python3 /usr/local/lib/hoxpi/hoxpi_autoupdate.py --status        # letztes Ergebnis
```

---

## English summary

HoxPi can keep itself up to date (the installer asks; switch in the dashboard under
*Security → Functions → Automatic updates*). Once a day it checks the latest release. A version is
installed only if its package matches a signature file **signed with the project key** (the secret
key is not on GitHub, so a taken-over GitHub account cannot push code to heating systems) and the
release is at least 3 days old (`delay_days`). Only program files that already exist on the Pi are
replaced; settings stay untouched. Afterwards the affected services are restarted and checked; if
one does not run, all files are rolled back and that version is not tried again. Releases that need
new packages or `install.sh` are marked manual and only shown as a notice.
