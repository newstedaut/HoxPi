#!/bin/bash
# Run as root in the test container after release 1.3.0 was installed: leave marks in the old
# layout so that check_install.sh can prove the move kept them.
set -e
test -f /home/admin/hoxpi-features.json
python3 - <<'PY'
import json
p = "/home/admin/hoxpi-features.json"; d = json.load(open(p)); d["ci_marker"] = {"x": 1}; json.dump(d, open(p, "w"))
p = "/opt/hoxpi/whitelist.json"; d = json.load(open(p)); d.setdefault("allowed", []).append(31337); json.dump(d, open(p, "w"))
print(json.load(open("/home/admin/hoxpi-mcp/config.json"))["token"], file=open("/root/mcp_token_before", "w"))
PY
mkdir -p /home/admin/hoval-watch /home/admin/hoxpi-backups
echo '{"ci_marker": 1}' > /home/admin/hoval-watch/config.json
chown -R admin /home/admin/hoval-watch
touch /home/admin/hoxpi-backups/hoxpi_ci_old_backup.tar.gz
echo "# ci_marker own scrape job" >> /etc/prometheus/prometheus.yml
python3 - <<'PY'
import json
p = "/opt/hoxpi/registers.json"; d = json.load(open(p)); d.append(dict(d[0], reg=65000, name_de="ci_marker")) if isinstance(d, list) else None; json.dump(d, open(p, "w"))
PY
(crontab -u admin -l 2>/dev/null; echo "0 5 * * * /bin/true # ci_foreign_job") | crontab -u admin -
echo "--- crontab admin before the upgrade"; crontab -u admin -l
