"""Packaging must not expose nested custom data directories or local credentials."""
from pathlib import Path
import shutil
import subprocess
import sys
import zipfile


def test_source_bundle_excludes_nested_private_files(tmp_path):
    root = Path(__file__).resolve().parents[2]
    (tmp_path/'scripts').mkdir()
    shutil.copy2(root/'scripts/package_source.py',tmp_path/'scripts/package_source.py')
    files = {'backend/coach/demo.py':'# public', 'backend/.env':'secret',
             'backend/.env.production':'secret', 'backend/data/upload.txt':'private',
             'backend/custom/learning.db':'private', 'deploy/identity.pem':'secret',
             'backend/custom/learning.db-wal':'private', 'backend/custom/learning.db-shm':'private',
             'backend/custom/learning.sqlite3-journal':'private', 'backend/other/.ENV':'secret',
             'backend/other/Data/upload.txt':'private',
             'frontend/.cache/cache.txt':'private', '.env.example':'public example'}
    for name, text in files.items():
        path=tmp_path/name; path.parent.mkdir(parents=True,exist_ok=True); path.write_text(text)
    result=subprocess.run([sys.executable,str(tmp_path/'scripts/package_source.py')],capture_output=True)
    assert result.returncode==0,result.stderr.decode(errors='replace')
    with zipfile.ZipFile(tmp_path/'output/卡点教练-源码.zip') as bundle:
        names=bundle.namelist()
        assert '卡点教练/backend/coach/demo.py' in names
        assert '卡点教练/.env.example' in names
        for name in files:
            if name not in {'backend/coach/demo.py','.env.example'}:
                assert '卡点教练/'+name not in names
