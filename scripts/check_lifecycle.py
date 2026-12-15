"""Exercise real Windows launchers in an explicitly isolated output/ checkout."""
import argparse
import http.server
import json
import os
from pathlib import Path
import socket
import shutil
import subprocess
import threading
import tempfile
import urllib.request
import uuid

parser = argparse.ArgumentParser()
parser.add_argument('--project', required=True)
target = Path(parser.parse_args().project).resolve()
root = Path(__file__).resolve().parents[1]
if not __debug__:
    parser.error('Lifecycle checks require Python assertions. Run without -O.')
if not target.is_relative_to(root / 'output') or target == root / 'output' or (target / '.env').exists():
    parser.error('Use an isolated checkout under output/ without a .env file.')
# The backend falls back to POSTGRES_HOST even with DATABASE_URL unset. Local
# lifecycle fixtures must never create accounts in an inherited external DB.
env = {k: v for k, v in os.environ.items()
       if k.upper() not in {'PYTHONPATH', 'DATABASE_URL', 'REDIS_URL', 'DATA_DIR', 'UNIPORT_API_KEY', 'KADIAN_CLOUD_REVIEW',
                            'KADIAN_REVIEW_MODEL', 'KADIAN_REVIEW_DAILY_LIMIT'}
       and not k.upper().startswith('POSTGRES_')}
env.update(SEMANTIC_ENABLED='0', DATA_DIR=str(target / 'output/lifecycle-data'))
state_path = target / 'output/processes.json'

def run(script, *args, ok=True, extra=None):
    # Background Windows descendants can inherit pipe handles after the shell exits.
    with tempfile.TemporaryFile() as log:
        result = subprocess.run(['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', str(target / 'scripts' / script), *map(str,args)], env={**env, **(extra or {})}, stdout=log, stderr=log, stdin=subprocess.DEVNULL, timeout=70)
        log.seek(0)
        output = log.read().decode(errors='replace')
    assert (result.returncode == 0) == ok, output
    print(script, args, 'PASS', flush=True)
    return result

def state():
    return json.loads(state_path.read_text(encoding='utf-8-sig'))

def free_port():
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        return sock.getsockname()[1]

def request(port, path, token=None, body=None):
    headers = {'Content-Type': 'application/json'}
    if token: headers['Authorization'] = 'Bearer ' + token
    req = urllib.request.Request(f'http://127.0.0.1:{port}/api/{path}', headers=headers, data=json.dumps(body).encode() if body is not None else None)
    with urllib.request.urlopen(req, timeout=5) as response:
        return json.load(response)

def closed(port):
    with socket.socket() as sock:
        sock.settimeout(1)
        return sock.connect_ex(('127.0.0.1',port)) != 0

class OtherService(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200); self.end_headers()
        self.wfile.write(b'{"ok":true,"version":"1.0.0","retention_days":30,"storage":"sqlite"}')
    def log_message(self, *args): pass

port, next_port = free_port(), free_port()
other = http.server.ThreadingHTTPServer(('127.0.0.1',0), OtherService)
threading.Thread(target=other.serve_forever, daemon=True).start()
try:
    run('stop.ps1')
    run('start.ps1', '-NoBrowser', '-Port', port)
    original = state()
    health = request(port, 'health')
    assert health['storage'] == 'sqlite' and health['queue'] == 'local', 'Expected isolated SQLite and local queue'
    auth = request(port, 'auth/guest', body={})
    assert request(port, 'ai-review', auth['token'])=={'available':False}
    paper = request(port, 'assessments', auth['token'], {'pack_id':'mock-b'})
    assert len(paper['questions'])==18 and 'expected' not in str(paper)
    run('start.ps1', '-NoBrowser', '-Port', port)
    assert state()['server'] == original['server'], 'Repeated start replaced the managed process'
    run('start.ps1', '-NoBrowser', '-Port', other.server_port, ok=False)
    assert state()['server'] == original['server'], 'Port conflict destroyed existing state'
    run('start.ps1', '-NoBrowser', '-Port', next_port)
    assert closed(port), 'Changing port orphaned the old listener'
    assert request(next_port, 'sessions', auth['token']) == []
    assert request(next_port, 'assessments', auth['token'])['active'][0]['id']==paper['id']
    before_lan = state()['server']
    run('start.ps1', '-NoBrowser', '-Port', next_port, '-Lan')
    assert state()['lan'] and state()['server'] != before_lan
    # Simulate a recycled PID by keeping the PID but changing creation time.
    live = state(); stale = json.loads(json.dumps(live)); stale['server']['created'] = '2000-01-01T00:00:00Z'
    state_path.write_text(json.dumps(stale), encoding='utf-8')
    run('stop.ps1')
    assert request(next_port, 'health')['ok'], 'Stale identity stopped a different process'
    state_path.write_text(json.dumps(live), encoding='utf-8')
    run('stop.ps1'); run('stop.ps1')
    assert closed(next_port) and not state_path.exists()
    run('start.ps1', '-NoBrowser', '-Port', port, ok=False, extra={'DATABASE_URL':'not_a_dialect://invalid'})
    assert closed(port) and not state_path.exists(), 'Failed startup retained a listener or state'
    state_path.write_text(json.dumps({'project':'legacy-path','server':2147483647,'ollama':None}), encoding='utf-8')
    run('start.ps1', '-NoBrowser', '-Port', port, extra={'DATA_DIR':'output/lifecycle-data'})
    assert list(state_path.parent.glob('processes.json.legacy-*')), 'Expired legacy state was not archived'
    assert request(port, 'sessions', auth['token']) == [], 'Relative DATA_DIR or stop/start lost persisted identity'
    run('stop.ps1')
    legacy_name='legacy-data-'+uuid.uuid4().hex
    shutil.copytree(target/'output/lifecycle-data',target/'backend'/legacy_name)
    run('start.ps1', '-NoBrowser', '-Port', port, extra={'DATA_DIR':legacy_name})
    assert request(port, 'sessions', auth['token']) == [], 'Existing backend-relative data was ignored'
    (target/legacy_name).mkdir()
    current=state()['server']
    run('start.ps1', '-NoBrowser', '-Port', next_port, ok=False, extra={'DATA_DIR':legacy_name})
    assert state()['server']==current and request(port, 'health')['ok'], 'Ambiguous DATA_DIR stopped the existing service'
    run('stop.ps1')
    # A dummy configured service only exercises GET /ai-review. Never submit a cloud request.
    fixture = target/'.env'
    with fixture.open('x',encoding='utf-8') as out:
        out.write('KADIAN_CLOUD_REVIEW=1\nUNIPORT_API_KEY=fixture-only\nKADIAN_REVIEW_MODEL=deepseek-v4-pro\n')
    try:
        run('start.ps1','-NoBrowser','-Port',port)
        info=request(port,'ai-review',auth['token'])
        assert info['available'] and info['model']=='deepseek-v4-pro' and info['remaining']==1
        assert 'fixture-only' not in str(info)
    finally:
        fixture.unlink()
    print('PASS: local grading and mock persistence, opt-in AI configuration (no external request)')
    print('PASS: repeat start, foreign port, port/LAN switch, stale PID, repeated stop, failed startup cleanup, persisted identity')
finally:
    run('stop.ps1')
    other.shutdown(); other.server_close()
