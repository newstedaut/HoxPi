#!/bin/bash
# HoxPi configuration backup - nightly from /etc/cron.d/hoxpi (root, 03:17).
# Saves what makes this installation yours: everything in /etc/hoxpi, the keys and small state
# files and the register table from /var/lib/hoxpi, the systemd units with their drop-ins, the cron file and the Prometheus/Grafana/Mosquitto
# configuration, plus MANIFEST.txt (file <- source, md5) and system_info.txt for a restore.
# Program files are not saved - they come from the release (VERSION is recorded).
# No virtual environments, logs or measurement data. Keeps the last 14 archives.
# The archives contain credentials (2FA secret, MCP token): readable by root only.
set -u
HERE="$(cd "$(dirname "$0")" && pwd)"
PATHS="$HERE/hoxpi_paths.py"; [ -f "$PATHS" ] || PATHS="$HERE/../common/hoxpi_paths.py"
p() { python3 "$PATHS" "$1"; }
ETC=$(p ETC); STATE=$(p STATE); BDIR=$(p BACKUP_DIR); FEATURES=$(p FEATURES)
[ -n "$ETC" ] && [ -n "$BDIR" ] || { echo "$(date '+%F %T') Backup: Pfade nicht ermittelbar"; exit 1; }
python3 -c "import json,sys; sys.exit(0 if json.load(open(sys.argv[1])).get('backup',{}).get('enabled',True) else 1)" "$FEATURES" 2>/dev/null \
  || { echo "$(date '+%F %T') Backup deaktiviert (features.json)"; exit 0; }
umask 077
mkdir -p "$BDIR"; chmod 700 "$BDIR" 2>/dev/null
TS=$(date +%Y%m%d_%H%M%S)
OUT="$BDIR/hoxpi_$TS.tar.gz"
STAGE=$(mktemp -d)
trap 'rm -rf "$STAGE"' EXIT
MAN="$STAGE/MANIFEST.txt"
echo "# HoxPi backup $TS - file in archive <- source (md5)" > "$MAN"

# put <source> <folder in archive> - copies existing readable files only and records them
put() {
  local src="$1" dst="$2"
  [ -f "$src" ] && [ -r "$src" ] || return 0
  mkdir -p "$STAGE/$dst"
  cp -p "$src" "$STAGE/$dst/" 2>/dev/null || { echo "COPY FAILED $src" >> "$MAN"; return 0; }
  echo "$dst/$(basename "$src") <- $src ($(md5sum "$src" | cut -c1-32))" >> "$MAN"
}

for f in "$ETC"/*; do put "$f" etc-hoxpi; done
for n in schwarm.key schwarm.json autoupdate.json update.json datapoints_version.json sollzustand_state.json \
         hoxpi-schwarm.key hoxpi-schwarm.json; do put "$STATE/$n" var-lib-hoxpi; done
# the register table can be generated for other unit ids or extended by hand - install.sh keeps it, so it is saved
put "$(p REGISTERS)" var-lib-hoxpi
put "$(p REG_TEXTS)" var-lib-hoxpi
put "$STATE/discovery/discovery_found.json" var-lib-hoxpi/discovery
put "$(p PANEL_DIR)/bedienteil_katalog.csv" var-lib-hoxpi/panel
put /var/lib/private/hoxpi-exporter/cnt_max.json var-lib-hoxpi-exporter
put "$(p VERSION_F)" .
put /etc/default/hoxpi etc-default
put /etc/cron.d/hoxpi cron
for f in /etc/systemd/system/hoval-*.service /etc/systemd/system/hoval-*.timer /etc/systemd/system/hoxpi-*.service \
         /etc/systemd/system/can0.service /etc/systemd/system/can0-watchdog.service \
         /etc/systemd/system/grafana-server.service.d/override.conf; do put "$f" systemd; done
# own additions to the units (drop-ins), e.g. another dashboard port behind a login proxy
for d in /etc/systemd/system/hoval-*.service.d /etc/systemd/system/hoxpi-*.service.d; do
  [ -d "$d" ] || continue
  for f in "$d"/*.conf; do put "$f" "systemd/$(basename "$d")"; done
done
put /etc/prometheus/prometheus.yml                  prometheus
put /etc/grafana/provisioning/datasources/hoxpi.yaml grafana
put /etc/grafana/provisioning/dashboards/hoxpi.yaml grafana
put /var/lib/grafana/dashboards/hoxpi.json          grafana
for f in /etc/mosquitto/conf.d/*.conf; do put "$f" mosquitto; done

{ echo "# HoxPi backup $TS"; echo "## uname"; uname -a
  echo "## python packages"; dpkg -l 'python3-*' 2>/dev/null | grep -E "paho|can |pymodbus|qrcode|openpyxl"
  echo "## can0"; ip -details link show can0 2>/dev/null
  echo "## services (ExecStart | active | enabled)"
  for u in hoval-bridge hoval-status hoval-mqtt hoval-exporter hoxpi-mcp hoxpi-panel prometheus grafana-server mosquitto; do
    printf "%s | %s | %s | %s\n" "$u" "$(systemctl show -p ExecStart --value "$u" 2>/dev/null | grep -o 'argv\[\]=[^;]*' | head -1)" \
      "$(systemctl is-active "$u" 2>/dev/null)" "$(systemctl is-enabled "$u" 2>/dev/null)"
  done
} > "$STAGE/system_info.txt" 2>/dev/null

tar -czf "$OUT" -C "$STAGE" . || { echo "$(date '+%F %T') Backup: tar fehlgeschlagen"; exit 1; }
ls -1t "$BDIR"/hoxpi_*.tar.gz 2>/dev/null | tail -n +15 | xargs -r rm -f   # keep the last 14
echo "$(date '+%F %T') Backup: $OUT ($(du -h "$OUT" | cut -f1), $(tar tzf "$OUT" | grep -vc '/$') Dateien)"
