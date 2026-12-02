"""Publish an already-built UI without restarting the API or OCR jobs."""
import os
import shutil
import tarfile
from datetime import datetime
from pathlib import Path

root = Path('/opt/kadian')
stamp = datetime.now().strftime('%Y%m%d%H%M%S%f')
stage = root/'releases'/('ui-'+stamp)
live = root/'app/frontend/dist'
stage.mkdir(parents=True)
with tarfile.open(root/'ui-deploy.tar.gz') as archive:
    for member in archive.getmembers():
        parts = Path(member.name).parts
        if not parts or parts[0] != 'dist' or '..' in parts or member.issym() or member.islnk():
            raise ValueError('Unexpected UI archive entry')
    archive.extractall(stage, filter='data')
source = stage/'dist'
html = (source/'index.html').read_text()
if 'name="coach-api-base"' not in html:
    html = html.replace('<head>', '<head><meta name="coach-api-base" content="/kadian">')
assert 'content="/kadian"' in html and (source/'assets').is_dir()
shutil.copytree(live, root/'backups'/('ui-before-'+stamp))
# Keep older hashed assets so pages already open can finish loading.
for path in source.iterdir():
    if path.name == 'index.html': continue
    if path.is_dir(): shutil.copytree(path, live/path.name, dirs_exist_ok=True)
    else: shutil.copy2(path, live/path.name)
temporary = live/'index.next.html'
temporary.write_text(html)
os.replace(temporary, live/'index.html')
print('Published UI; API and existing OCR jobs were not restarted. Backup: ui-before-'+stamp)
