#!/bin/bash
set -Eeuo pipefail
root=/opt/kadian
# Fail before touching a running installation when prerequisites are missing.
[[ $EUID -eq 0 ]] || { echo 'Run this server installer as root.' >&2; exit 1; }
for command in python3 tar curl nginx systemctl; do command -v "$command" >/dev/null; done
for file in "$root/deploy.tar.gz" "$root/models.tar.gz" "$root/venv/bin/pip" "$root/venv/bin/python" /etc/nginx/sites-available/yingxu-acme; do
    [[ -f "$file" ]] || { echo "Missing prerequisite: $file" >&2; exit 1; }
done
[[ -x "$root/venv/bin/pip" && -x "$root/venv/bin/python" ]] || { echo 'Virtual environment executables are not executable.' >&2; exit 1; }
tar -tzf "$root/deploy.tar.gz" >/dev/null
tar -tzf "$root/models.tar.gz" >/dev/null
nginx -t
python3 - <<'PY'
from pathlib import Path
import tarfile
root = Path('/opt/kadian')
with tarfile.open(root/'deploy.tar.gz') as bundle:
    names = set()
    for member in bundle:
        path = Path(member.name)
        if not path.parts and member.isdir(): continue
        if path.is_absolute() or '..' in path.parts or not (member.isfile() or member.isdir()) or path.parts[0] not in {'backend', 'frontend', 'deploy'}:
            raise ValueError('Unsafe deployment archive entry')
        names.add(path.as_posix())
    required = {'backend/coach/main.py', 'frontend/dist/index.html', 'deploy/requirements-server-lock.txt', 'deploy/kadian.service', 'deploy/kadian.nginx.conf'}
    if not required <= names: raise ValueError('Incomplete deployment bundle')
with tarfile.open(root/'models.tar.gz') as bundle:
    for member in bundle:
        path = Path(member.name)
        if path.is_absolute() or '..' in path.parts or not (member.isfile() or member.isdir()):
            raise ValueError('Unsafe model archive entry')
config = Path('/etc/nginx/sites-available/yingxu-acme').read_text()
if config.count('  ssl_protocols TLSv1.2 TLSv1.3;') != 1:
    raise ValueError('Unexpected Nginx configuration; inspect before deployment')
PY
backup="$root/backups/before-install-$(date +%Y%m%d%H%M%S)-$$"
install -d -m 700 "$backup"
for file in /etc/nginx/sites-available/yingxu-acme /etc/nginx/snippets/kadian.conf /etc/nginx/conf.d/kadian-limit.conf /etc/systemd/system/kadian.service; do
    if [[ -e "$file" ]]; then cp -a "$file" "$backup/$(basename "$file")"; fi
done
was_active=0
systemctl is-active --quiet kadian && was_active=1
mutations_started=0
failed_install() {
    trap - ERR
    if [[ $mutations_started -eq 0 ]]; then
        if [[ $was_active -eq 1 ]]; then systemctl start kadian || true; fi
        echo "Backup failed before app changes. Inspect incomplete backup: $backup" >&2
        exit 1
    fi
    systemctl stop kadian 2>/dev/null || true
    for file in /etc/nginx/sites-available/yingxu-acme /etc/nginx/snippets/kadian.conf /etc/nginx/conf.d/kadian-limit.conf /etc/systemd/system/kadian.service; do
        saved="$backup/$(basename "$file")"
        if [[ -e "$saved" ]]; then cp -a "$saved" "$file"; else rm -f -- "$file"; fi
    done
    systemctl daemon-reload || true
    nginx -t && systemctl reload nginx || true
    echo "Installation failed; kadian is stopped. Restore app/venv from $backup after inspection; current data was not replaced." >&2
    exit 1
}
trap failed_install ERR
if systemctl cat kadian >/dev/null 2>&1; then systemctl stop kadian; fi
if [[ -d "$root/data" ]]; then cp -a "$root/data" "$backup/data"; fi
if [[ -d "$root/app" ]]; then cp -a "$root/app" "$backup/app"; fi
cp -a "$root/venv" "$backup/venv"
echo "BACKUP=$backup"
mutations_started=1
id kadian >/dev/null 2>&1 || useradd --system --home-dir "$root" --shell /usr/sbin/nologin kadian
install -d -o kadian -g kadian -m 700 "$root/data"
install -d -m 755 "$root/app" "$root/backups"
tar -xzf "$root/deploy.tar.gz" -C "$root/app"
"$root/venv/bin/pip" install -r "$root/app/deploy/requirements-server-lock.txt" > "$root/install.log" 2>&1
"$root/venv/bin/pip" check >> "$root/install.log" 2>&1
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
nginx -t
systemctl reload nginx
systemctl is-active kadian yingxu
trap - ERR
