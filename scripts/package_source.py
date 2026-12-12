"""Create a shareable source bundle without private data, accounts or tool caches."""
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parents[1]
target = ROOT/'output/卡点教练-源码.zip'
target.parent.mkdir(exist_ok=True)
included_roots = {'backend', 'frontend', 'android', 'scripts', 'docs', 'evaluation', 'deploy'}
excluded_parts = {'node_modules', '__pycache__', '.pytest_cache', '.gradle', 'build', 'data', '.git', '.venv', '.cache', '.tools'}
root_files = {'README.md', 'Dockerfile', 'compose.yaml', '.env.example', '.gitignore', '.gitattributes', '.dockerignore', '启动项目.cmd', '停止项目.cmd', '手机联机启动.cmd'}
count = 0
# Reproducible tar archives may set mtime to 1970. Clamp it to the ZIP date range.
with zipfile.ZipFile(target, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=6,
                     strict_timestamps=False) as archive:
    for path in ROOT.iterdir():
        if path.is_file() and path.name in root_files:
            archive.write(path, '卡点教练/'+path.name)
            count += 1
    for name in sorted(included_roots):
        for path in (ROOT/name).rglob('*'):
            if not path.is_file(): continue
            relative = path.relative_to(ROOT)
            if relative.as_posix().startswith('docs/reference/'): continue
            if any(part.casefold() in excluded_parts for part in relative.parts): continue
            if path.suffix.lower() in ('.pyc', '.keystore', '.tsbuildinfo', '.log', '.db', '.sqlite', '.sqlite3', '.pem', '.key'): continue
            filename = path.name.casefold()
            if filename == '.env' or (filename.startswith('.env.') and filename != '.env.example'): continue
            if any(filename.endswith(extension + sidecar) for extension in ('.db', '.sqlite', '.sqlite3') for sidecar in ('-wal', '-shm', '-journal')): continue
            if relative.as_posix().startswith('android/app/src/main/assets/'): continue
            if path.name == 'local.properties': continue
            archive.write(path, '卡点教练/'+relative.as_posix())
            count += 1
    evidence_names = {'卡点教练-debug.apk', 'backend-tests.log', 'frontend-tests.log', 'frontend-build.log', 'android-build.log', 'ocr-smoke.json', 'synthetic-evaluation.json', 'ocr-printed-fixture.png', 'pdf-test-fixture.pdf', 'browser-delivery-check.json', 'browser-depth-cloud.log', 'browser-knowledge-cloud.log', 'browser-workshop-cloud.log', 'browser-progress-cloud.log'}
    evidence_names.update({'browser-ui-cloud.log', 'browser-ui-local.log', 'browser-depth-local.log', 'browser-knowledge-local.log', 'browser-workshop-local.log', 'browser-progress-local.log', 'browser-transfer-local.log', 'browser-transfer-cloud.log'})
    evidence_names.update({'browser-exam-local.log', 'browser-exam-cloud.log', 'server-tests-v18.log'})
    evidence_names.update({'browser-course-local.log', 'browser-course-cloud.log', 'server-tests-v19.log'})
    evidence_names.update({'browser-remediation-local.log', 'browser-remediation-cloud.log', 'server-tests-v110.log'})
    evidence = [path for path in (ROOT/'output').iterdir() if path.is_file() and path.name in evidence_names]
    evidence.extend((ROOT/'output/playwright').glob('*.png'))
    for path in evidence:
        archive.write(path, '卡点教练/'+path.relative_to(ROOT).as_posix())
        count += 1
print(f'{target.name}: {count} files, {target.stat().st_size:,} bytes; no data/, .env, virtual environment, node_modules or caches.')
