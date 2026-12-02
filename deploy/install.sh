#!/bin/bash
set -euo pipefail
root=/opt/kadian
id kadian >/dev/null 2>&1 || useradd --system --home-dir "$root" --shell /usr/sbin/nologin kadian
install -d -o kadian -g kadian -m 700 "$root/data"
install -d -m 755 "$root/app" "$root/backups"
tar -xzf "$root/deploy.tar.gz" -C "$root/app"
"$root/venv/bin/pip" install -r "$root/app/deploy/requirements-server-lock.txt" > "$root/install.log" 2>&1
models=$("$root/venv/bin/python" -c 'import rapidocr,pathlib; print(pathlib.Path(rapidocr.__file__).parent / "models")')
mkdir -p "$models"
tar -xzf "$root/models.tar.gz" -C "$models"
python3 - <<'PY'
from pathlib import Path
p=Path('/opt/kadian/app/frontend/dist/index.html')
s=p.read_text()
if 'name="coach-api-base"' not in s:
    s=s.replace('<head>', '<head><meta name="coach-api-base" content="/kadian">')
p.write_text(s)
PY
install -m 644 "$root/app/deploy/kadian.service" /etc/systemd/system/kadian.service
systemctl daemon-reload
systemctl enable --now kadian
systemctl restart kadian
for i in $(seq 1 30); do curl -fsS http://127.0.0.1:4312/api/health && break || sleep 1; done
curl -fsS http://127.0.0.1:4312/api/health >/dev/null
backup="$root/backups/nginx-before-$(date +%Y%m%d%H%M%S).conf"
cp -p /etc/nginx/sites-available/yingxu-acme "$backup"
install -m 644 "$root/app/deploy/kadian.nginx.conf" /etc/nginx/snippets/kadian.conf
printf '%s\n' 'limit_req_zone $binary_remote_addr zone=kadian_api:10m rate=10r/s;' > /etc/nginx/conf.d/kadian-limit.conf
python3 - <<'PY'
from pathlib import Path
p=Path('/etc/nginx/sites-available/yingxu-acme')
s=p.read_text()
anchor='  ssl_protocols TLSv1.2 TLSv1.3;'
include='  include /etc/nginx/snippets/kadian.conf;'
assert s.count(anchor)==1
if include not in s: s=s.replace(anchor, anchor+'\n'+include)
p.write_text(s)
PY
if ! nginx -t; then
    cp -p "$backup" /etc/nginx/sites-available/yingxu-acme
    nginx -t
    exit 1
fi
systemctl reload nginx
systemctl is-active kadian yingxu
