#!/bin/bash
# Checks a finished installation (run as root inside the test container). Usage: check_install.sh [upgrade]
set -u
FAIL=0
ok()   { echo "OK    $*"; }
bad()  { echo "FAIL  $*"; FAIL=1; }
chk()  { local msg="$1"; shift; if "$@" >/dev/null 2>&1; then ok "$msg"; else bad "$msg"; fi; }

echo "== layout"
chk "layout is fhs"                     test "$(python3 /opt/hoxpi/hoxpi_paths.py LAYOUT)" = fhs
chk "/etc/default/hoxpi says fhs"       grep -qx 'HOXPI_LAYOUT=fhs' /etc/default/hoxpi
for d in /opt/hoxpi /etc/hoxpi /var/lib/hoxpi /var/log/hoxpi /var/backups/hoxpi; do chk "dir $d" test -d "$d"; done
chk "/opt/hoxpi owned by root"          test "$(stat -c %U /opt/hoxpi)" = root
chk "/opt/hoxpi not group/world writable" test "$(stat -c %a /opt/hoxpi)" = 755
chk "system user hoxpi"                 id hoxpi
for f in hoxpi_paths.py VERSION hoval_bridge.py hoval_status.py hoval_exporter.py hoval_keepalive.py hoval_watch.py \
         hoval_sollzustand.py hoxpi_backup.sh hoxpi_update_check.py hoxpi_schwarm.py hoxpi_autoupdate.py hoval_mqtt.py \
         hoxpi_mcp.py hoxpi_panel.py hoxpi_assistent.html; do chk "program file $f" test -f "/opt/hoxpi/$f"; done
for f in features.json sollzustand.json whitelist.json mcp.json panel.json; do chk "config $f" test -f "/etc/hoxpi/$f"; done
chk "registers generated"               test -s /var/lib/hoxpi/registers.json
chk "mcp.json not world readable"       test "$(stat -c %a:%U:%G /etc/hoxpi/mcp.json)" = 640:root:hoxpi
chk "MCP server does not run as root"   test "$(systemctl show -p User --value hoxpi-mcp)" = hoxpi
chk "MCP server answers on its port"    bash -c 'for i in 1 2 3 4 5 6 7 8 9 10; do (exec 3<>/dev/tcp/127.0.0.1/8808) 2>/dev/null && exit 0; sleep 2; done; exit 1'
chk "features.json readable for hoxpi"  runuser -u hoxpi -- test -r /etc/hoxpi/features.json
chk "cron file"                         test -f /etc/cron.d/hoxpi
chk "cron runs jobs as hoxpi"           grep -q ' hoxpi /usr/bin/python3 /opt/hoxpi/hoval_keepalive.py' /etc/cron.d/hoxpi
chk "nothing left in a home directory"  bash -c '! ls /home/*/hoxpi-features.json /home/*/hoval_keepalive.py /home/*/hoval-bridge /home/*/hoxpi-mcp-venv 2>/dev/null | grep -q .'
chk "old updater location gone"         test ! -e /usr/local/lib/hoxpi
chk "no unit points into a home dir"    bash -c '! grep -l "/home/" /etc/systemd/system/hoval-*.service /etc/systemd/system/hoxpi-*.service'

echo "== services"
sleep 5
for s in hoval-bridge hoval-status hoval-exporter hoval-mqtt hoxpi-mcp hoxpi-panel; do
  if systemctl is-active --quiet "$s"; then ok "$s active"; else bad "$s not active"; journalctl -u "$s" -n 25 --no-pager; fi
done
chk "dashboard answers on port 80"      curl -fs -o /dev/null --max-time 10 http://127.0.0.1/
chk "security page"                     curl -fs -o /dev/null --max-time 10 http://127.0.0.1/sicherheit
chk "assistant page"                    curl -fs -o /dev/null --max-time 10 http://127.0.0.1/assistent
chk "footer shows the version"          bash -c 'curl -fs http://127.0.0.1/ | grep -q "HoxPi $(cat /opt/hoxpi/VERSION)"'
chk "modbus port 502 open"              bash -c 'exec 3<>/dev/tcp/127.0.0.1/502'
chk "exporter metrics"                  curl -fs -o /dev/null --max-time 10 http://127.0.0.1:9101/metrics
chk "exporter has its own state directory" test -d /var/lib/private/hoxpi-exporter
chk "bridge writes its state file"      test -s /var/lib/hoxpi/bridge_state.json

echo "== jobs as the service user"
if [ "${1:-}" = upgrade ]; then   # release 1.3.0 switched the keepalive on - the move must keep that choice
  chk "keepalive still on after the move" bash -c '! sudo -u hoxpi python3 /opt/hoxpi/hoval_keepalive.py 2>&1 | grep -q deaktiviert'
  # 1.3.0 also shipped the guard switched on with target registers. It keeps running after the move; on the
  # empty test bus it finds deviations, so its exit code depends on timing - what counts is that it works and logs.
  chk "guard still on after the move"   bash -c 'sudo -u hoxpi python3 /opt/hoxpi/hoval_sollzustand.py; test -s /var/log/hoxpi/sollzustand.log'
else
  chk "keepalive is off by default"     bash -c 'sudo -u hoxpi python3 /opt/hoxpi/hoval_keepalive.py | grep -q deaktiviert'
  chk "guard is off by default"         bash -c 'sudo -u hoxpi python3 /opt/hoxpi/hoval_sollzustand.py && test ! -e /var/log/hoxpi/sollzustand.log'
fi
chk "fault watcher runs"                sudo -u hoxpi python3 /opt/hoxpi/hoval_watch.py
chk "watch state written"               test -s /var/lib/hoxpi/watch/state.json
chk "update check runs"                 sudo -u hoxpi python3 /opt/hoxpi/hoxpi_update_check.py
chk "self-update check mode"            python3 /opt/hoxpi/hoxpi_autoupdate.py --check
chk "backup runs"                       bash /opt/hoxpi/hoxpi_backup.sh
chk "backup archive exists"             bash -c 'ls /var/backups/hoxpi/hoxpi_*.tar.gz'
chk "backup contains the configuration" bash -c 'tar tzf "$(ls -1t /var/backups/hoxpi/hoxpi_*.tar.gz | head -1)" | grep -q etc-hoxpi/features.json'
chk "backup contains the register table" bash -c 'tar tzf "$(ls -1t /var/backups/hoxpi/hoxpi_*.tar.gz | head -1)" | grep -q var-lib-hoxpi/registers.json'

if [ "${1:-}" = upgrade ]; then
  echo "== settings survived the move"
  chk "features marker kept"            grep -q '"ci_marker"' /etc/hoxpi/features.json
  chk "whitelist marker kept"           grep -q '31337' /etc/hoxpi/whitelist.json
  chk "MCP token kept"                  bash -c 'grep -q "$(cat /root/mcp_token_before)" /etc/hoxpi/mcp.json'
  chk "watch config kept"               grep -q '"ci_marker"' /etc/hoxpi/watch.json
  chk "own Prometheus config kept"      grep -q ci_marker /etc/prometheus/prometheus.yml
  chk "own register table kept"         grep -q ci_marker /var/lib/hoxpi/registers.json
  chk "old cron lines removed"          bash -c '! crontab -u admin -l 2>/dev/null | grep -Eq "hoval_keepalive|hoval_watch|hoxpi_backup|hoxpi_schwarm|hoxpi_update_check"'
  chk "foreign cron line kept"          bash -c 'crontab -u admin -l | grep -q ci_foreign_job'
  chk "old backups moved"               bash -c 'ls /var/backups/hoxpi | grep -q ci_old_backup'
  cp /etc/cron.d/hoxpi /tmp/cron_before
  chk "second run changes nothing"      bash -c 'cd /src && bash install.sh --yes --kein-schwarm >/tmp/second.log 2>&1 && grep -q ci_marker /etc/hoxpi/features.json'
  chk "second run keeps the cron times" cmp -s /tmp/cron_before /etc/cron.d/hoxpi
fi
echo
[ "$FAIL" = 0 ] && echo "ALL CHECKS PASSED" || echo "SOME CHECKS FAILED"
exit $FAIL
