#!/bin/bash
# HoxPi-Installation auf Raspberry Pi (Debian 13 bzw. Raspberry Pi OS "Trixie", arm64)
# Als root ausfuehren: sudo bash install.sh            (interaktiv)
#                      sudo bash install.sh --yes      (alles automatisch, inkl. Grafana/MQTT)
#                      bash install.sh --dry-run       (nur zeigen, was passieren wuerde - aendert NICHTS,
#                                                       braucht kein root; mit --yes kombinierbar)
#                      --schwarm / --kein-schwarm      (Schwarmwissen ohne Rueckfrage ein/aus; --yes allein
#                                                       schaltet es NICHT ein, dafuer braucht es eine Zustimmung)
# Getestet auf: Raspberry Pi 4 (2 GB), Debian 13, USB-CAN DSD-TECH SH-C30G
set -e
set -o pipefail

YES=0; DRY=0; SCHWARM=""
for arg in "$@"; do
  case "$arg" in
    --yes|-y)      YES=1 ;;
    --dry-run|-n)  DRY=1 ;;
    --schwarm)     SCHWARM=ja ;;
    --kein-schwarm) SCHWARM=nein ;;
    -h|--help)
      sed -n '2,9p' "$0"; exit 0 ;;
    *) echo "Unbekannte Option: $arg  (erlaubt: --yes, --dry-run, --schwarm, --kein-schwarm, --help)"; exit 2 ;;
  esac
done
cd "$(dirname "$0")"
ADM=${SUDO_USER:-root}
# Standard-Verzeichnisse (Filesystem Hierarchy Standard, Issue #6) - dieselben wie in common/hoxpi_paths.py
CODE=/opt/hoxpi; ETC=/etc/hoxpi; STATE=/var/lib/hoxpi; LOGD=/var/log/hoxpi; BAK=/var/backups/hoxpi
SVC=hoxpi                                    # Systembenutzer fuer Cronjobs, MQTT und Panel
# Installation von vor 1.4 (alles im Home-Verzeichnis)? Dann wird sie in Schritt 3 umgezogen.
OLD_HOME=""
if [ -r /etc/default/hoxpi ] && ! grep -q '^HOXPI_LAYOUT=fhs' /etc/default/hoxpi; then
  OLD_HOME=$(sed -n 's/^HOXPI_HOME=//p' /etc/default/hoxpi | head -1 | tr -d '"')
fi
if [ -z "$OLD_HOME" ] && [ ! -e "$ETC/features.json" ]; then
  for h in "/home/${SUDO_USER:-admin}" /home/admin; do
    if [ -f "$h/hoxpi-features.json" ]; then OLD_HOME=$h; break; fi
  done
fi
WARN=0

# ---------------------------------------------------------------------------
# Hilfsfunktionen
# ---------------------------------------------------------------------------
# install_unit: systemd-Unit einspielen
install_unit() { run install -m 644 "$1" "/etc/systemd/system/$(basename "$1")"; }
# mv_old: eine Datei der alten Installation an den neuen Platz verschieben (nur wenn dort noch nichts liegt)
mv_old() {
  [ -e "$1" ] || return 0
  if [ -e "$2" ]; then echo "  $2 vorhanden - $1 bleibt liegen"; return 0; fi
  if [ "$DRY" = "1" ]; then echo "  [dry-run] mv $1 -> $2"; return 0; fi
  mkdir -p "$(dirname "$2")"; mv "$1" "$2"; echo "  $1 -> $2"
}
# run: fuehrt einen aendernden Befehl aus - im Trockenlauf wird er nur angezeigt.
run() {
  if [ "$DRY" = "1" ]; then
    printf '  [dry-run] %s\n' "$*"
  else
    "$@"
  fi
}
# ask: j/N-Frage; bei --yes automatisch ja, im Trockenlauf ebenfalls ja (zeigt den vollen Umfang)
ask() {
  if [ "$YES" = "1" ] || [ "$DRY" = "1" ]; then a=j; else read -r -p "$1 [j/N] " a; fi
  [ "$a" = "j" ] || [ "$a" = "J" ]
}
# ask_ja: J/n-Frage mit Vorgabe JA (leere Eingabe = ja); --yes und Trockenlauf = ja
ask_ja() {
  if [ "$YES" = "1" ] || [ "$DRY" = "1" ]; then a=j; else read -r -p "$1 [J/n] " a; fi
  [ "$a" != "n" ] && [ "$a" != "N" ]
}
# ask_jn: Frage OHNE Vorgabe - es zaehlt nur ein getipptes j oder n (Zustimmung muss ausdruecklich sein).
# Ohne Eingabemoeglichkeit (--yes, Trockenlauf, kein Terminal) gilt nein.
ask_jn() {
  if [ "$YES" = "1" ] || [ "$DRY" = "1" ]; then return 1; fi
  while true; do
    read -r -p "$1 [j/n] " a || return 1
    case "$a" in j|J) return 0 ;; n|N) return 1 ;; *) echo "  Bitte j oder n tippen." ;; esac
  done
}
warn() { echo "WARNUNG: $*"; WARN=$((WARN+1)); }
die()  { echo "FEHLER: $*"; exit 1; }
# Bei einem unerwarteten Abbruch sagen, WO es geklemmt hat (statt stumm zu sterben)
STEP="Start"
trap 'rc=$?; [ $rc -ne 0 ] && echo "" && echo "ABBRUCH in Schritt \"$STEP\" (Exit $rc). Nichts weiter geaendert - Fehler oben beheben und install.sh erneut starten (ist idempotent)."' EXIT

echo "=== HoxPi-Installation ==="
[ "$DRY" = "1" ] && echo "*** TROCKENLAUF: es wird nichts installiert oder veraendert ***"
if [ "$(id -u)" != "0" ]; then
  [ "$DRY" = "1" ] || die "Bitte mit sudo ausfuehren (fuer den Trockenlauf: bash install.sh --dry-run)."
fi

# ---------------------------------------------------------------------------
# 0) Vorpruefungen (nur lesen - laufen auch im Trockenlauf komplett durch)
# ---------------------------------------------------------------------------
STEP="0) Vorpruefungen"
echo "--- 0) Vorpruefungen ---"

# 0a) Betriebssystem / Paketmanager
if ! command -v apt-get >/dev/null 2>&1; then
  die "apt-get nicht gefunden - install.sh ist fuer Debian/Raspberry Pi OS gedacht."
fi
if [ -r /etc/os-release ]; then
  . /etc/os-release
  echo "OS: ${PRETTY_NAME:-unbekannt} ($(uname -m))"
  case "${VERSION_ID:-0}" in
    13|1[4-9]) ;;
    12) warn "Debian 12 'Bookworm' erkannt - liefert Python 3.11, HoxPi braucht 3.12+ (Trixie empfohlen)." ;;
    *)  warn "Unbekannte Debian-Version '${VERSION_ID:-?}' - Installation ungetestet." ;;
  esac
fi
case "$(uname -m)" in
  aarch64|x86_64) ;;
  armv7l) warn "32-Bit-System (armv7l) - HoxPi ist auf arm64 getestet; python3-pymodbus kann fehlen." ;;
  *)      warn "Architektur $(uname -m) ungetestet." ;;
esac

# 0b) Python-Version
if ! command -v python3 >/dev/null 2>&1; then
  die "python3 nicht gefunden (apt-get install python3)."
fi
PYV=$(python3 -c 'import sys; print("%d.%d.%d" % sys.version_info[:3])')
if ! python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3, 12) else 1)'; then
  echo "FEHLER: Python $PYV gefunden - HoxPi braucht Python 3.12+."
  echo "Raspberry Pi OS 'Bookworm' liefert nur 3.11 - bitte 'Trixie' (Debian 13) verwenden."
  exit 1
fi
echo "OK: Python $PYV"

# 0c) Alle Dateien da, die installiert werden? (schuetzt vor unvollstaendigem Download/Clone)
MISSING=""
for f in tools/gen_registers.py tools/gen_reg_texts.py bridge/hoval_bridge.py bridge/whitelist.example.json \
         dashboard/hoval_status.py dashboard/verlauf_module.py dashboard/display_module.py \
         exporter/hoval_exporter.py hoxpi-features.example.json \
         keepalive/hoval_keepalive.py watch/hoval_watch.py backup/hoxpi_backup.sh \
         tools/hoxpi_update_check.py tools/hoxpi_schwarm.py tools/hoxpi_autoupdate.py update-manifest.json VERSION \
         systemd/hoval-bridge.service systemd/hoval-status.service systemd/hoval-exporter.service; do
  [ -f "$f" ] || MISSING="$MISSING $f"
done
[ -z "$MISSING" ] || die "Dateien fehlen im Repo-Verzeichnis:$MISSING  (unvollstaendiger Download? git clone erneut ausfuehren)"
echo "OK: alle Installationsdateien vorhanden"

# 0d) CAN-Adapter (USB-CAN angesteckt?). Kein Abbruch - der Adapter kann auch spaeter kommen.
CANDEV=$(ls -d /sys/class/net/can* 2>/dev/null | head -1 || true)
if [ -n "$CANDEV" ]; then
  echo "OK: CAN-Interface $(basename "$CANDEV") erkannt"
  if command -v ip >/dev/null 2>&1; then
    ip -details link show "$(basename "$CANDEV")" 2>/dev/null | grep -q "bitrate 50000" \
      && echo "    (laeuft bereits mit 50 kbit/s)" || true
  fi
else
  if lsusb 2>/dev/null | grep -qiE "CAN|canable|1d50:606f|0483:1234"; then
    warn "USB-CAN-Geraet per lsusb sichtbar, aber kein can*-Netzwerkinterface - Kernelmodul (gs_usb/slcan) fehlt?"
  else
    warn "Kein CAN-Interface (can0) gefunden - USB-CAN-Adapter angesteckt? Dienste werden trotzdem installiert; can0.service startet erst, wenn der Adapter da ist."
  fi
  if [ "$DRY" != "1" ] && [ "$YES" != "1" ]; then
    ask "Ohne CAN-Adapter fortfahren?" || die "Abgebrochen - Adapter anstecken und erneut starten."
  fi
fi

# 0e) Platz / Netz
AVAIL_MB=$(df -Pm / | awk 'NR==2{print $4}')
[ "${AVAIL_MB:-0}" -ge 1500 ] || warn "Nur ${AVAIL_MB} MB frei auf / - fuer Pakete (+Grafana ca. 150 MB) knapp."
if ! getent hosts deb.debian.org >/dev/null 2>&1; then
  warn "deb.debian.org nicht aufloesbar - kein Internet/DNS? apt-get wird scheitern."
fi

# 0f) Bestehende Installation erkennen (idempotent, aber gut zu wissen)
if [ -d "$CODE" ] || systemctl list-unit-files 2>/dev/null | grep '^hoval-bridge' >/dev/null; then
  echo "Hinweis: bestehende HoxPi-Installation gefunden - Dateien werden aktualisiert, Einstellungen in /etc/hoxpi bleiben erhalten."
fi
[ "$WARN" = "0" ] && echo "Vorpruefungen: alles OK" || echo "Vorpruefungen: $WARN Warnung(en), siehe oben"

# ---------------------------------------------------------------------------
# 1) Pakete
# ---------------------------------------------------------------------------
STEP="1) Pakete"
echo "--- 1) Pakete ---"
run apt-get update
# --no-upgrade: fehlende Pakete installieren, vorhandene nicht nebenbei auf eine neue Version heben
# (ein erneuter Lauf von install.sh soll z. B. kein Grafana-Update ausloesen)
run apt-get install -y --no-upgrade python3 python3-can python3-pymodbus python3-openpyxl python3-qrcode python3-paho-mqtt can-utils curl

# ---------------------------------------------------------------------------
# 2) Hoval-Datenpunktliste
# ---------------------------------------------------------------------------
STEP="2) Hoval-Datenpunktliste"
echo "--- 2) Hoval-Datenpunktliste ---"
XLSX_URL="https://cdn.hoval.com/toptronice-gateway-modbus-datapoints_hybris_original.xlsx"
# zweite Quelle, falls Hoval die erste umzieht (die alte Adresse leitete im Dezember 2026 auf einen nicht mehr vorhandenen Host um)
XLSX_URL2="https://www.hoval.com/misc/TTE/TTE-GW-Modbus-datapoints.xlsx"
XLSX=$(ls ./*.xlsx 2>/dev/null | head -1 || true)
# Die Liste wird nur gebraucht, um die Registertabelle zu erzeugen. Gibt es schon eine (erneuter Lauf,
# Umzug einer alten Installation), geht es ohne - auch ohne Internet.
HAVE_REG=""
for r in "$STATE/registers.json" "$CODE/registers.json" "${OLD_HOME:-/nonexistent}/hoval-bridge/registers.json"; do
  [ -s "$r" ] && [ -s "$(dirname "$r")/reg_texts.json" ] && HAVE_REG="$r" && break
done
if [ -z "$XLSX" ] && [ -n "$HAVE_REG" ]; then
  echo "Registertabelle vorhanden ($HAVE_REG) - die Datenpunktliste wird nicht gebraucht."
elif [ -z "$XLSX" ]; then
  echo "Keine xlsx gefunden. Bitte die offizielle Hoval-Datenpunktliste herunterladen"
  echo "  $XLSX_URL"
  echo "und neben install.sh legen (wird aus Urheberrechtsgruenden nicht mitgeliefert)."
  if ask "Jetzt automatisch herunterladen?"; then
    if [ "$DRY" = "1" ]; then
      run curl -fL -o TTE-GW-Modbus-datapoints.xlsx "$XLSX_URL"
      XLSX=./TTE-GW-Modbus-datapoints.xlsx
    else
      if ! curl -fL --retry 2 -o TTE-GW-Modbus-datapoints.xlsx "$XLSX_URL" \
         && ! curl -fL --retry 2 -o TTE-GW-Modbus-datapoints.xlsx "$XLSX_URL2"; then
        rm -f TTE-GW-Modbus-datapoints.xlsx
        die "Download fehlgeschlagen (Netz? Adresse geaendert?). Datei von Hand besorgen ($XLSX_URL) und neben install.sh legen."
      fi
      # eine Fehlerseite statt der Tabelle erkennen (xlsx ist ein ZIP-Archiv)
      if [ "$(head -c 2 TTE-GW-Modbus-datapoints.xlsx)" != "PK" ]; then
        rm -f TTE-GW-Modbus-datapoints.xlsx
        die "Die geladene Datei ist keine xlsx-Tabelle. Datei von Hand besorgen ($XLSX_URL) und neben install.sh legen."
      fi
      XLSX=./TTE-GW-Modbus-datapoints.xlsx
    fi
  else
    die "Ohne Datenpunktliste geht es nicht weiter."
  fi
fi
[ -n "$XLSX" ] && echo "Nutze: $XLSX"

# ---------------------------------------------------------------------------
# 3) Dateien installieren
# ---------------------------------------------------------------------------
STEP="3) Dateien installieren"
echo "--- 3) Dateien installieren ---"
# Systembenutzer und Verzeichnisse
if ! id "$SVC" >/dev/null 2>&1; then run useradd --system --home-dir "$STATE" --no-create-home --shell /usr/sbin/nologin "$SVC"; fi
run install -d -m 755 -o root -g root "$CODE"
run install -d -m 2775 -o root -g "$SVC" "$ETC"
run install -d -m 2775 -o "$SVC" -g "$SVC" "$STATE" "$STATE/watch" "$STATE/discovery" "$LOGD"
run install -d -m 700 -o root -g root "$BAK"

# Umzug einer Installation von vor 1.4: Einstellungen und Zustand wandern an die Standardplaetze.
# Es wird nur verschoben, nie ueberschrieben; alte Programmkopien werden entfernt.
if [ -n "$OLD_HOME" ] && [ -d "$OLD_HOME" ]; then
  echo "  Installation im alten Layout gefunden ($OLD_HOME) - ziehe auf die Standard-Verzeichnisse um"
  [ "$DRY" = "1" ] || systemctl stop hoval-bridge hoval-status hoval-exporter hoval-mqtt hoxpi-mcp hoxpi-panel 2>/dev/null || true
  mv_old "$OLD_HOME/hoxpi-features.json"       "$ETC/features.json"
  mv_old "$OLD_HOME/hoxpi-sollzustand.json"    "$ETC/sollzustand.json"
  # Bridge-Verzeichnis der alten Installation: /opt/hoxpi (install.sh) oder ein echtes
  # Verzeichnis <home>/hoval-bridge (Einrichtung von Hand nach der frueheren Anleitung)
  for B in "$CODE" "$OLD_HOME/hoval-bridge"; do
    [ -d "$B" ] || continue
    mv_old "$B/whitelist.json"                 "$ETC/whitelist.json"
    mv_old "$B/auth.json"                      "$ETC/auth.json"
    mv_old "$B/labels.json"                    "$ETC/labels.json"
    mv_old "$B/modbus_allow_ip"                "$ETC/modbus_allow_ip"
    for n in bridge_state.json cache_last.json registers.json reg_texts.json datapoints_version.json; do mv_old "$B/$n" "$STATE/$n"; done
  done
  mv_old "$OLD_HOME/hoval-watch/config.json"   "$ETC/watch.json"
  mv_old "$OLD_HOME/hoxpi-mcp/config.json"     "$ETC/mcp.json"
  mv_old "$OLD_HOME/hoxpi_panel/config.json"   "$ETC/panel.json"
  mv_old "$OLD_HOME/WARTUNG"                   "$ETC/WARTUNG"
  mv_old "$OLD_HOME/hoval-watch/state.json"    "$STATE/watch/state.json"
  mv_old "$OLD_HOME/hoval-watch/alerts.log"    "$LOGD/alerts.log"
  mv_old "$OLD_HOME/.sollzustand_state.json"   "$STATE/sollzustand_state.json"
  mv_old "$OLD_HOME/sollzustand.log"           "$LOGD/sollzustand.log"
  mv_old "$OLD_HOME/hoxpi-update.json"         "$STATE/update.json"
  mv_old "$OLD_HOME/hoxpi-autoupdate.json"     "$STATE/autoupdate.json"
  mv_old "$OLD_HOME/hoxpi-schwarm.json"        "$STATE/schwarm.json"
  mv_old "$OLD_HOME/hoxpi-schwarm.key"         "$STATE/schwarm.key"
  mv_old "$OLD_HOME/discovery_data/discovery_found.json" "$STATE/discovery/discovery_found.json"
  mv_old "$OLD_HOME/hoxpi_panel/panel.log"     "$LOGD/panel.log"
  mv_old "$OLD_HOME/hoxpi_panel/audit_writes.log" "$LOGD/panel_audit_writes.log"
  # Zustand des Panel-Dienstes (Kataloge, Seitenwerte, Bilder). Programm, Sicherungskopien und
  # Bytecode gehoeren nicht nach /var/lib und bleiben im alten Verzeichnis liegen.
  if [ -d "$OLD_HOME/hoxpi_panel" ]; then for x in "$OLD_HOME"/hoxpi_panel/*; do
    case "$(basename "$x")" in *.py|*.py.*|*.bak*|__pycache__|config.json*|panel.log*|audit_writes.log*) continue ;; esac
    [ -e "$x" ] && mv_old "$x" "$STATE/panel/$(basename "$x")"; done; fi
  if [ -d "$OLD_HOME/hoxpi-backups" ]; then for x in "$OLD_HOME"/hoxpi-backups/*; do [ -e "$x" ] && mv_old "$x" "$BAK/$(basename "$x")"; done; fi
  if [ "$DRY" = "1" ]; then echo "  [dry-run] alte Programmkopien, Cronzeilen und den Link $OLD_HOME/hoval-bridge entfernen"
  else
    rm -f "$OLD_HOME/hoval_keepalive.py" "$OLD_HOME/hoval_watch.py" "$OLD_HOME/hoval_sollzustand.py" "$OLD_HOME/hoxpi_backup.sh" \
          "$OLD_HOME/hoxpi_update_check.py" "$OLD_HOME/hoxpi_schwarm.py" "$OLD_HOME/hoxpi-version" "$OLD_HOME/.hoxpi-schwarm.lock" \
          "$OLD_HOME/hoval-mqtt/hoval_mqtt.py" "$OLD_HOME/hoxpi-mcp/hoxpi_mcp.py" /usr/local/lib/hoxpi/hoxpi_autoupdate.py /etc/cron.d/hoxpi-autoupdate
    [ -L "$OLD_HOME/hoval-bridge" ] && rm -f "$OLD_HOME/hoval-bridge"
    rm -rf "$OLD_HOME/hoxpi-mcp-venv"
    rmdir "$OLD_HOME/hoval-watch" "$OLD_HOME/hoxpi-mcp" "$OLD_HOME/hoxpi_panel" "$OLD_HOME/hoval-mqtt" "$OLD_HOME/hoxpi-backups" \
          "$OLD_HOME/discovery_data" /usr/local/lib/hoxpi 2>/dev/null || true
    OLD_USER=$(stat -c %U "$OLD_HOME" 2>/dev/null || echo "")
    # Wer die Einstellungen bisher in seinem Home bearbeitet hat, darf das in /etc/hoxpi weiterhin (Gruppe)
    if [ -n "$OLD_USER" ] && [ "$OLD_USER" != "root" ] && id "$OLD_USER" >/dev/null 2>&1; then usermod -aG "$SVC" "$OLD_USER" || true; fi
    if [ -n "$OLD_USER" ] && crontab -u "$OLD_USER" -l >/dev/null 2>&1; then
      TMPCRON=$(mktemp)
      crontab -u "$OLD_USER" -l | grep -vE "hoval_keepalive|hoval_watch\.py|hoval_sollzustand|hoxpi_backup|hoxpi_update_check|hoxpi_schwarm" > "$TMPCRON" || true
      crontab -u "$OLD_USER" "$TMPCRON"; rm -f "$TMPCRON"
    fi
  fi
fi
if [ "$DRY" = "1" ]; then echo "  [dry-run] /etc/default/hoxpi: HOXPI_LAYOUT=fhs"
else echo "HOXPI_LAYOUT=fhs" > /etc/default/hoxpi; chmod 644 /etc/default/hoxpi; fi
run install -m 644 common/hoxpi_paths.py VERSION "$CODE/"
# Eine vorhandene Registertabelle bleibt (sie kann fuer andere Unit-IDs erzeugt oder ergaenzt sein);
# aktualisiert wird sie mit update_datapoints.py, nicht durch einen erneuten Lauf von install.sh.
if [ -s "$STATE/registers.json" ]; then echo "  $STATE/registers.json vorhanden - bleibt unveraendert"
else run python3 tools/gen_registers.py "$XLSX" "1,520,143" "$STATE/registers.json"; fi
if [ -s "$STATE/reg_texts.json" ]; then echo "  $STATE/reg_texts.json vorhanden - bleibt unveraendert"
else run python3 tools/gen_reg_texts.py "$XLSX" "$STATE/registers.json" "$STATE/reg_texts.json"; fi
run install -m 755 bridge/hoval_bridge.py "$CODE/"
# whitelist nur beim ersten Mal (anlagenspezifisch, nie ueberschreiben)
if [ -f "$ETC/whitelist.json" ]; then echo "  whitelist.json vorhanden - bleibt unveraendert"
else run install -m 664 -g "$SVC" bridge/whitelist.example.json "$ETC/whitelist.json"; fi
run install -m 755 dashboard/hoval_status.py "$CODE/"
# Module der Seiten /verlauf und /display muessen neben hoval_status.py liegen
run install -m 644 dashboard/verlauf_module.py dashboard/display_module.py "$CODE/"
run install -m 755 exporter/hoval_exporter.py "$CODE/"
[ -f assistant/hoxpi_assistent.html ] && run install -m 644 assistant/hoxpi_assistent.html "$CODE/"
run install -m 755 tools/update_datapoints.py tools/gen_registers.py tools/gen_reg_texts.py "$CODE/"

STEP="3b) Zusatzfunktionen"
echo "--- 3b) Zusatzfunktionen: Feature-Schalter, Keepalive, Waechter, Sollzustand, Backup ---"
# Zentrale Feature-Schalter (auch im Dashboard: Sicherheit -> Funktionen)
if [ -f "$ETC/features.json" ]; then echo "  $ETC/features.json vorhanden - bleibt unveraendert"
else run install -m 664 -g "$SVC" hoxpi-features.example.json "$ETC/features.json"; fi
# Keepalive: haelt bei relais-freiem Betrieb die Eingaenge 30-046/057/066 = AUS (Bus statt Kontakt)
run install -m 755 keepalive/hoval_keepalive.py "$CODE/"
# Stoerungs-Waechter + Verdichter-Kurzzyklus-Alarm (meldet an Home Assistant / Logdatei / Webhook)
run install -m 755 watch/hoval_watch.py "$CODE/"
# Sollzustands-Waechter: stellt nach Stromausfall/Wartung die Grund-Betriebsart selbst wieder her (Pause: sudo touch /etc/hoxpi/WARTUNG)
run install -m 755 watch/hoval_sollzustand.py "$CODE/"
if [ -f "$ETC/sollzustand.json" ]; then echo "  $ETC/sollzustand.json vorhanden - bleibt unveraendert"
else run install -m 664 -g "$SVC" watch/hoxpi-sollzustand.example.json "$ETC/sollzustand.json"; fi
# Naechtliches versioniertes Backup aller Skripte + Configs
run install -m 755 backup/hoxpi_backup.sh "$CODE/"
# Cronjobs (User admin) idempotent eintragen:
CRONLINES="*/5 * * * * $SVC /usr/bin/python3 $CODE/hoval_keepalive.py >> $LOGD/keepalive.log 2>&1
*/2 * * * * $SVC /usr/bin/python3 $CODE/hoval_watch.py >/dev/null 2>&1
*/5 * * * * $SVC /usr/bin/python3 $CODE/hoval_sollzustand.py >/dev/null 2>&1
17 3 * * * root /bin/bash $CODE/hoxpi_backup.sh >> $LOGD/backup.log 2>&1"
# Update-Hinweis: einmal pro Woche latest.json vom GitHub-Release holen (nur Versionsnummer,
# es wird NICHTS ueber die Anlage gesendet). Zufaellige Zeit, damit nicht alle Pis gleichzeitig fragen.
run install -m 755 tools/hoxpi_update_check.py "$CODE/"
UPD_EXPLICIT=$(python3 -c "import json,sys;d=json.load(open(sys.argv[1]));print('ja' if 'update_check' in d else '')" "$ETC/features.json" 2>/dev/null || true)
if [ -n "$UPD_EXPLICIT" ]; then
  echo "  Update-Hinweis: bestehende Einstellung in $ETC/features.json bleibt"
else
  echo "  HoxPi kann einmal pro Woche auf GitHub nachsehen, ob es eine neue Version gibt."
  echo "  Dabei wird nur eine Datei mit der Versionsnummer geladen - keine Anlagedaten, keine Kennung."
  echo "  GitHub zaehlt diese Abrufe; so sehen wir ungefaehr, wie viele HoxPi laufen. Abschaltbar im Dashboard."
  if ask_ja "Ueber neue HoxPi-Versionen informieren?"; then UPD=true; else UPD=false; fi
  if [ "$DRY" = "1" ]; then echo "  [dry-run] $ETC/features.json: update_check.enabled=$UPD"
  else python3 - "$ETC/features.json" "$UPD" <<'PYEOF'
import json, sys
p, v = sys.argv[1], sys.argv[2] == "true"
d = json.load(open(p))
d["update_check"] = {"enabled": v}
open(p, "w").write(json.dumps(d, indent=1, ensure_ascii=False) + "\n")
PYEOF
  fi
fi
# Schwarmwissen: taeglicher anonymer Austausch von Strukturwissen ueber oeffentliche Nostr-Relays.
# Nur mit ausdruecklicher Zustimmung (keine Vorgabe). Das Skript wird immer installiert, tut ohne
# "schwarm": {"enabled": true} aber nichts und baut keine Verbindung auf.
run install -m 755 tools/hoxpi_schwarm.py "$CODE/"
SW_EXPLICIT=$(python3 -c "import json,sys;d=json.load(open(sys.argv[1]));print('ja' if isinstance(d.get('schwarm'),dict) and 'enabled' in d['schwarm'] else '')" "$ETC/features.json" 2>/dev/null || true)
if [ -n "$SW_EXPLICIT" ] && [ -z "$SCHWARM" ]; then
  echo "  Schwarmwissen: bestehende Einstellung in $ETC/features.json bleibt"
elif [ -z "$SCHWARM" ] && [ "$YES" = "1" ]; then
  echo "  Schwarmwissen: bleibt aus (--yes fragt nicht; einschalten im Dashboard oder mit --schwarm)"
else
  if [ -z "$SCHWARM" ]; then
    echo ""
    echo "  Willst du dem Projekt helfen? (Schwarmwissen)"
    echo "  Dein HoxPi teilt dann anonym mit anderen HoxPi, welche Datenpunkte an deiner Anlage antworten"
    echo "  und welche nie, dazu die Nummern der Stoerungen der letzten 90 Tage. Keine Messwerte, keine"
    echo "  Zeitpunkte, keine Adresse, keine Seriennummer. Abgelegt wird das auf oeffentlichen Nostr-Relays"
    echo "  (dezentral, kein HoxPi-Server, kein offener Port); deren Betreiber sehen dabei wie jeder"
    echo "  Webserver deine IP-Adresse. Zurueck bekommst du Hinweise aus baugleichen Anlagen. An deiner"
    echo "  Anlage wird dadurch nie etwas verstellt. Jederzeit im Dashboard abschaltbar (zieht das Paket zurueck)."
    echo "  Details: docs/SCHWARM.md"
    if ask_jn "Schwarmwissen einschalten?"; then SCHWARM=ja; else SCHWARM=nein; fi
  fi
  if [ "$SCHWARM" = "ja" ]; then SW=true; else SW=false; fi
  if [ "$DRY" = "1" ]; then echo "  [dry-run] $ETC/features.json: schwarm.enabled=$SW"
  else python3 - "$ETC/features.json" "$SW" <<'PYEOF'
import json, sys
p, v = sys.argv[1], sys.argv[2] == "true"
d = json.load(open(p))
s = d.get("schwarm") if isinstance(d.get("schwarm"), dict) else {}
s["enabled"] = v
d["schwarm"] = s
open(p, "w").write(json.dumps(d, indent=1, ensure_ascii=False) + "\n")
PYEOF
  fi
fi
# Selbstupdate: spielt neue, vom Projektschluessel unterschriebene Versionen von selbst ein (root, taeglich).
# Ersetzt nur vorhandene Programmdateien, prueft danach die Dienste und spielt bei einem Fehler alles zurueck.
run install -m 755 -o root -g root tools/hoxpi_autoupdate.py "$CODE/"
AU_EXPLICIT=$(python3 -c "import json,sys;d=json.load(open(sys.argv[1]));print('ja' if isinstance(d.get('auto_update'),dict) and 'enabled' in d['auto_update'] else '')" "$ETC/features.json" 2>/dev/null || true)
if [ -n "$AU_EXPLICIT" ]; then
  echo "  Selbstupdate: bestehende Einstellung in $ETC/features.json bleibt"
else
  echo ""
  echo "  HoxPi kann sich selbst aktuell halten: Neue Versionen werden nur eingespielt, wenn sie vom"
  echo "  Projekt unterschrieben und einige Tage alt sind. Einstellungen bleiben unberuehrt; laeuft nach"
  echo "  dem Update ein Dienst nicht, wird alles zurueckgespielt. Abschaltbar im Dashboard."
  if ask_ja "HoxPi automatisch aktuell halten?"; then AU=true; else AU=false; fi
  if [ "$DRY" = "1" ]; then echo "  [dry-run] $ETC/features.json: auto_update.enabled=$AU"
  else python3 - "$ETC/features.json" "$AU" <<'PYEOF'
import json, sys
p, v = sys.argv[1], sys.argv[2] == "true"
d = json.load(open(p))
a = d.get("auto_update") if isinstance(d.get("auto_update"), dict) else {}
a["enabled"] = v
d["auto_update"] = a
open(p, "w").write(json.dumps(d, indent=1, ensure_ascii=False) + "\n")
PYEOF
  fi
fi
# Zufaellige Zeiten, damit nicht alle Pis gleichzeitig fragen - bei einem erneuten Lauf bleiben die einmal
# gewaehlten Zeiten stehen (keep_time liest sie aus der vorhandenen /etc/cron.d/hoxpi).
keep_time() {
  local t
  t=$(grep -v '^#' /etc/cron.d/hoxpi 2>/dev/null | grep -F " $CODE/$1 " | head -1 | awk '{print $1,$2,$3,$4,$5}')
  if [ -n "$t" ]; then echo "$t"; else echo "$2"; fi
}
CRONLINES="$CRONLINES
$(keep_time hoxpi_autoupdate.py "$(( RANDOM % 60 )) $(( RANDOM % 24 )) * * *") root /usr/bin/python3 $CODE/hoxpi_autoupdate.py >/dev/null 2>&1
$(keep_time hoxpi_schwarm.py "$(( RANDOM % 60 )) $(( RANDOM % 24 )) * * *") $SVC /usr/bin/python3 $CODE/hoxpi_schwarm.py >/dev/null 2>&1
$(keep_time hoxpi_update_check.py "$(( RANDOM % 60 )) $(( RANDOM % 24 )) * * $(( RANDOM % 7 ))") $SVC /usr/bin/python3 $CODE/hoxpi_update_check.py >/dev/null 2>&1"
if [ "$DRY" = "1" ]; then
  echo "  [dry-run] /etc/cron.d/hoxpi schreiben:"
  echo "$CRONLINES" | sed 's/^/             /'
else
  { echo "# HoxPi - geschrieben von install.sh. Keepalive, Sollzustand, Schwarm und Selbstupdate tun nichts,"
    echo "# solange sie in $ETC/features.json nicht ausdruecklich eingeschaltet sind."
    echo "SHELL=/bin/sh"; echo "PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"
    echo "$CRONLINES"; } > /etc/cron.d/hoxpi
  chmod 644 /etc/cron.d/hoxpi
  : > "$LOGD/keepalive.log"; chown "$SVC:$SVC" "$LOGD/keepalive.log"
  echo "Cronjobs in /etc/cron.d/hoxpi eingetragen (Keepalive */5, Waechter */2, Sollzustand */5, Backup 03:17, Update-Hinweis woechentlich)."
  echo "Hinweis: Keepalive und Sollzustands-Waechter schreiben an die Anlage und sind bei einer Neuinstallation AUS."
  echo "         Einschalten: Dashboard -> Sicherheit -> Funktionen (Sollzustand: Register vorher in $ETC/sollzustand.json eintragen)."
fi

# Rechte: Einstellungen fuer den Dienstbenutzer lesbar, Geheimnisse nur fuer root
if [ "$DRY" != "1" ]; then
  for n in features.json sollzustand.json whitelist.json labels.json watch.json; do
    [ -f "$ETC/$n" ] && { chown "root:$SVC" "$ETC/$n"; chmod 664 "$ETC/$n"; }
  done
  [ -f "$ETC/auth.json" ] && { chown root:root "$ETC/auth.json"; chmod 600 "$ETC/auth.json"; }
  # mcp.json enthaelt das Zugangstoken: nur root und der Dienstbenutzer (der MCP-Server laeuft nicht als root)
  [ -f "$ETC/mcp.json" ] && { chown "root:$SVC" "$ETC/mcp.json"; chmod 640 "$ETC/mcp.json"; }
  [ -f "$ETC/panel.json" ] && { chown "root:$SVC" "$ETC/panel.json"; chmod 660 "$ETC/panel.json"; }
  chown -R "$SVC:$SVC" "$STATE" "$LOGD"
  chown -R root:root "$CODE"
  [ -f "$STATE/schwarm.key" ] && chmod 600 "$STATE/schwarm.key"
fi

# ---------------------------------------------------------------------------
# 4) CAN-Interface + Dienste
# ---------------------------------------------------------------------------
STEP="4) CAN-Interface + Dienste"
echo "--- 4) CAN-Interface + Dienste ---"
[ -f systemd/can0.service ] && run install -m 644 systemd/can0.service /etc/systemd/system/
run install -m 644 systemd/hoval-bridge.service /etc/systemd/system/
run install -m 644 systemd/hoval-status.service /etc/systemd/system/
run install -m 644 systemd/hoval-exporter.service /etc/systemd/system/
[ -f avahi/hoxpi-device-info.service ] && [ -d /etc/avahi/services ] && run install -m 644 avahi/hoxpi-device-info.service /etc/avahi/services/
run systemctl daemon-reload
if [ "$DRY" = "1" ]; then
  run systemctl enable --now can0
else
  systemctl enable --now can0 2>/dev/null || warn "can0.service konnte nicht starten (USB-CAN angesteckt?) - startet automatisch nach Neustart mit Adapter."
fi
run systemctl enable hoval-bridge hoval-status hoval-exporter
run systemctl restart hoval-bridge hoval-status hoval-exporter

# ---------------------------------------------------------------------------
# 4b) Optional: Home Assistant
# ---------------------------------------------------------------------------
STEP="4b) Home Assistant / MQTT"
echo "--- 4b) Optional: Home Assistant (MQTT-Auto-Discovery) ---"
if ask "Home-Assistant-Anbindung per MQTT installieren (empfohlen, wenn HA genutzt wird)?"; then
  run apt-get install -y --no-upgrade mosquitto mosquitto-clients
  run install -m 755 mqtt/hoval_mqtt.py "$CODE/"
  install_unit systemd/hoval-mqtt.service
  run systemctl daemon-reload
  run systemctl enable --now mosquitto
  run systemctl enable hoval-mqtt
  run systemctl restart hoval-mqtt
  echo "In Home Assistant nur die MQTT-Integration auf diesen Broker zeigen lassen -"
  echo "alle Werte + Steuerung erscheinen automatisch (Geraet 'HoxPi Waermepumpe')."
else
  echo "Uebersprungen - spaeter jederzeit nachinstallierbar (oder im Dashboard abschaltbar)."
fi

# Panel und MCP-Server stehen vor der Statistik: bei einem Umzug sind ihre Dienste angehalten und sollen
# nicht auf die (lange) Paketinstallation von Prometheus/Grafana warten.
# ---------------------------------------------------------------------------
# 4c) Optional: Panel-Dienst fuer die Seite /display
# ---------------------------------------------------------------------------
STEP="4c) Panel-Dienst"
echo "--- 4c) Optional: Panel-Dienst (Seite /display mit eigenen Bus-Abfragen) ---"
echo "Die Seite /display funktioniert auch ohne ihn (Werte aus der Bridge). Der Dienst startet im"
echo "Modus 'trocken' (sendet nichts). Live-Betrieb und Schreiben erst bewusst in /etc/hoxpi/panel.json einschalten."
if ask "Panel-Dienst installieren (startet trocken)?"; then
  run install -m 755 panel/hoxpi_panel.py "$CODE/"
  run install -d -m 2775 -o "$SVC" -g "$SVC" "$STATE/panel"
  if [ -f "$ETC/panel.json" ]; then echo "  $ETC/panel.json vorhanden - bleibt unveraendert"
  else run install -m 660 -o root -g "$SVC" panel/config.example.json "$ETC/panel.json"; fi
  install_unit systemd/hoxpi-panel.service
  run systemctl daemon-reload
  run systemctl enable hoxpi-panel
  run systemctl restart hoxpi-panel
fi

# ---------------------------------------------------------------------------
# 4d) Optional: MCP-Server
# ---------------------------------------------------------------------------
STEP="4d) MCP-Server"
echo "--- 4d) Optional: KI-Schnittstelle (MCP-Server) ---"
if ask "MCP-Server installieren (KI-Assistenten wie Claude koennen die Anlage inspizieren)?"; then
  VENV=$CODE/mcp-venv
  if [ "$DRY" = "1" ]; then
    run python3 -m venv "$VENV"
    run "$VENV/bin/pip" install --quiet "mcp>=1.12,<2"
  else
    python3 -m venv "$VENV" || die "python3 -m venv fehlgeschlagen (python3-venv installiert?)."
    # mcp 2.x hat FastMCP umbenannt (MCPServer); hoxpi_mcp.py ist fuer die 1.x-Reihe geschrieben
    "$VENV/bin/pip" install --quiet "mcp>=1.12,<2" || die "pip install mcp fehlgeschlagen (Netz? python3-venv installiert?)."
  fi
  run install -m 755 mcp/hoxpi_mcp.py "$CODE/"
  if [ -f "$ETC/mcp.json" ]; then :
  elif [ "$DRY" = "1" ]; then echo "  [dry-run] $ETC/mcp.json anlegen: {\"enable_write\": false, \"port\": 8808, \"token\": \"<zufall>\"}"
  else MCPTOK=$(head -c 32 /dev/urandom | base64 | tr -dc 'A-Za-z0-9' | head -c 40)
  printf '{"enable_write": false, "port": 8808, "token": "%s"}\n' "$MCPTOK" > "$ETC/mcp.json"
  chown "root:$SVC" "$ETC/mcp.json"; chmod 640 "$ETC/mcp.json"
  echo "  MCP-Token (im KI-Client als 'Authorization: Bearer <token>' eintragen): $MCPTOK"; fi
  install_unit systemd/hoxpi-mcp.service
  run systemctl daemon-reload
  run systemctl enable hoxpi-mcp
  run systemctl restart hoxpi-mcp
fi

# ---------------------------------------------------------------------------
# 5) Optional: Prometheus + Grafana
# ---------------------------------------------------------------------------
STEP="5) Prometheus + Grafana"
echo "--- 5) Optional: Statistik (Prometheus + Grafana) ---"
if ask "Grafana-Statistik installieren (ca. 150 MB)?"; then
  run apt-get install -y --no-upgrade --no-install-recommends prometheus
  # Eine eigene Prometheus-Konfiguration bleibt; die mitgelieferte liegt dann daneben.
  if [ -f /etc/prometheus/prometheus.yml ] && grep -q hoval /etc/prometheus/prometheus.yml \
     && ! cmp -s prometheus/prometheus.yml /etc/prometheus/prometheus.yml; then
    run install -m 644 prometheus/prometheus.yml /etc/prometheus/prometheus.yml.hoxpi-neu
    warn "/etc/prometheus/prometheus.yml ist angepasst und bleibt; die mitgelieferte Fassung liegt als prometheus.yml.hoxpi-neu daneben."
  else
    run install -m 644 prometheus/prometheus.yml /etc/prometheus/prometheus.yml
  fi
  if grep -q retention /etc/default/prometheus 2>/dev/null; then :
  elif [ "$DRY" = "1" ]; then echo "  [dry-run] /etc/default/prometheus: ARGS=\"--storage.tsdb.retention.time=400d\" anhaengen"
  else echo 'ARGS="--storage.tsdb.retention.time=400d"' >> /etc/default/prometheus; fi
  run mkdir -p /etc/apt/keyrings
  if [ "$DRY" = "1" ]; then
    echo "  [dry-run] Grafana-APT-Key nach /etc/apt/keyrings/grafana.gpg + Quelle /etc/apt/sources.list.d/grafana.list"
  else
    curl -fsSL --retry 3 https://apt.grafana.com/gpg.key | gpg --batch --yes --dearmor -o /etc/apt/keyrings/grafana.gpg \
      || die "Grafana-Signaturschluessel nicht ladbar (Netz?). Grafana spaeter nachinstallieren, Rest ist fertig."
    echo "deb [signed-by=/etc/apt/keyrings/grafana.gpg] https://apt.grafana.com stable main" > /etc/apt/sources.list.d/grafana.list
  fi
  run apt-get update
  run apt-get install -y --no-upgrade grafana
  run install -m 644 grafana/datasource-hoxpi.yaml /etc/grafana/provisioning/datasources/hoxpi.yaml
  run install -m 644 grafana/dashboards-hoxpi.yaml /etc/grafana/provisioning/dashboards/hoxpi.yaml
  run install -d -o grafana -g grafana /var/lib/grafana/dashboards
  run install -m 644 -o grafana -g grafana grafana/dashboard-hoxpi.json /var/lib/grafana/dashboards/hoxpi.json
  run mkdir -p /etc/systemd/system/grafana-server.service.d
  run install -m 644 grafana/grafana-override.conf /etc/systemd/system/grafana-server.service.d/override.conf
  run systemctl daemon-reload
  run systemctl enable --now prometheus grafana-server
fi

# ---------------------------------------------------------------------------
# 7) Abschluss + Selbsttest
# ---------------------------------------------------------------------------
STEP="7) Abschluss"
echo ""
if [ "$DRY" = "1" ]; then
  echo "=== Trockenlauf beendet - nichts veraendert ==="
  echo "Echte Installation:  sudo bash install.sh        (oder --yes fuer alles automatisch)"
  trap - EXIT; exit 0
fi

echo "--- Selbsttest ---"
sleep 3
for s in hoval-bridge hoval-status hoval-exporter; do
  if systemctl is-active --quiet "$s"; then echo "OK:   $s laeuft"
  else warn "$s laeuft NICHT - 'journalctl -u $s -n 30' zeigt warum (haeufig: CAN-Adapter fehlt)."; fi
done
if systemctl is-active --quiet can0; then echo "OK:   can0 hochgefahren"
else warn "can0 nicht aktiv - ohne CAN-Adapter liefert die Bridge keine Werte."; fi
# Port des Dashboards: 80, ausser ein eigener Unit-Zusatz setzt HOXPI_HTTP_PORT (z. B. hinter einem Login-Proxy)
DPORT=$(systemctl show -p Environment --value hoval-status 2>/dev/null | tr ' ' '\n' | sed -n 's/^HOXPI_HTTP_PORT=//p' | tail -1)
DPORT=${DPORT:-80}
if curl -fs -o /dev/null --max-time 5 "http://127.0.0.1:$DPORT/"; then echo "OK:   Dashboard antwortet auf Port $DPORT"
else warn "Dashboard antwortet nicht auf Port $DPORT (journalctl -u hoval-status)."; fi

echo ""
echo "=== Fertig === ($WARN Warnung(en))"
echo "Dashboard:   http://<pi-ip>/             (Uebersicht, Register, Integration)"
echo "Assistent:   Inbetriebnahme-Assistent im Dashboard bzw. assistant/hoxpi_assistent.html"
echo "Modbus-TCP:  <pi-ip>:502                 (offizielle Loxone-Hoval-Templates)"
echo "Grafana:     http://<pi-ip>:3000/d/hoxpi (falls installiert)"
echo ""
echo "Naechste Schritte:"
echo " 1. Dashboard oeffnen -> Seite Sicherheit -> 2FA einrichten (empfohlen):"
echo "    danach sind Schreibfreigaben + Feature-Schalter per Authenticator-Code geschuetzt."
echo " 2. Inbetriebnahme-Assistent durchlaufen -> passt /etc/hoxpi/features.json an die Anlage an"
echo "    (Heizkreise, relais-frei/klassisch, Home Assistant ja/nein)."
echo " 3. Seite Register: nur die Sollwert-Register freigeben, die Loxone/HA schreiben soll."
echo ""
echo "Nur im vertrauenswuerdigen Heimnetz betreiben."
trap - EXIT
