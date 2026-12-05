"""Linux-only isolated installer regression; all service/network commands are stubbed.

Run as root on a test Linux host with the kadian account present. Production paths
are replaced before execution; all writes are restricted to TemporaryDirectory.
"""
import io
import os
from pathlib import Path
import subprocess
import tarfile
import tempfile
import unittest

SOURCE = Path(__file__).with_name('install.sh').read_text()

class InstallerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='kadian-installer-test-')
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.root = self.base/'kadian'; self.nginx = self.base/'nginx'
        for path in ['kadian/app','kadian/data','kadian/venv/bin','nginx/sites-available','nginx/snippets','nginx/conf.d','systemd','bin']:
            (self.base/path).mkdir(parents=True, exist_ok=True)
        self.site = self.nginx/'sites-available/yingxu-acme'
        self.site.write_text('server {\n  ssl_protocols TLSv1.2 TLSv1.3;\n}\n')
        (self.base/'systemd/kadian.service').write_text('old service')
        (self.nginx/'snippets/kadian.conf').write_text('old snippet')
        (self.nginx/'conf.d/kadian-limit.conf').write_text('old limit')
        (self.root/'app/old.txt').write_text('old app')
        (self.root/'data/learning.db').write_text('private data')
        (self.root/'data/learning.db-wal').write_text('private wal')
        self.executable(self.root/'venv/bin/pip', '#!/bin/bash\nexit 0\n')
        self.executable(self.root/'venv/bin/python', '#!/bin/bash\nprintf "%s\\n" "'+str(self.root/'models')+'"\n')
        self.executable(self.base/'bin/systemctl', '#!/bin/bash\nprintf "%s\\n" "$*" >> "'+str(self.base/'services.log')+'"\nexit 0\n')
        self.executable(self.base/'bin/curl', '#!/bin/bash\necho \'{"ok":true}\'\n')
        self.executable(self.base/'bin/nginx', '#!/usr/bin/env python3\nfrom pathlib import Path\nimport sys\ns=Path('+repr(str(self.nginx/'snippets/kadian.conf'))+').read_text()\nsys.exit(1 if "BROKEN" in s else 0)\n')
        self.script = self.base/'install.sh'
        text = SOURCE.replace('/opt/kadian', str(self.root)).replace('/etc/nginx', str(self.nginx)).replace('/etc/systemd/system', str(self.base/'systemd'))
        assert '/opt/kadian' not in text and '/etc/nginx' not in text and '/etc/systemd/system' not in text
        self.script.write_text(text)
        self.env = {**os.environ, 'PATH':str(self.base/'bin')+os.pathsep+os.environ['PATH']}
        self.bundle()

    def executable(self, path, text):
        path.write_text(text); path.chmod(0o755)

    def bundle(self, broken=False, unsafe=False, prefixed=False):
        entries = {'backend/coach/main.py':'# fixture', 'frontend/dist/index.html':'<head></head>', 'deploy/requirements-server-lock.txt':'', 'deploy/kadian.service':'fixture', 'deploy/kadian.nginx.conf':'BROKEN' if broken else 'valid snippet'}
        if unsafe: entries['../outside.txt'] = 'bad'
        for name, content in [('deploy.tar.gz', entries), ('models.tar.gz', {'model.onnx':'fixture'})]:
            with tarfile.open(self.root/name, 'w:gz') as tar:
                for path, data in content.items():
                    raw=data.encode(); info=tarfile.TarInfo('./'+path if prefixed else path); info.size=len(raw)
                    tar.addfile(info, io.BytesIO(raw))

    def run_install(self):
        return subprocess.run(['bash',str(self.script)], env=self.env, capture_output=True, text=True, timeout=30)

    def test_success_backs_up_app_venv_data_and_wal(self):
        result=self.run_install(); self.assertEqual(result.returncode,0,result.stderr)
        backup=next((self.root/'backups').iterdir())
        self.assertEqual(backup.stat().st_mode & 0o777,0o700)
        for path in ['app/old.txt','data/learning.db','data/learning.db-wal','venv/bin/pip']:
            self.assertEqual((backup/path).read_bytes(),(self.root/path).read_bytes())
        self.assertIn('content="/kadian"',(self.root/'app/frontend/dist/index.html').read_text())

    def test_missing_model_bundle_leaves_existing_app_and_service_untouched(self):
        (self.root/'models.tar.gz').unlink()
        self.assertNotEqual(self.run_install().returncode,0)
        self.assertFalse((self.base/'services.log').exists())
        self.assertFalse((self.root/'backups').exists())
        self.assertEqual((self.root/'app/old.txt').read_text(),'old app')

    def test_standard_dot_prefixed_tar_paths_are_accepted(self):
        self.bundle(prefixed=True)
        result=self.run_install(); self.assertEqual(result.returncode,0,result.stderr)

    def test_backup_failure_restarts_old_service_without_changing_app(self):
        self.executable(self.base/'bin/cp', '#!/bin/bash\nif [[ "$2" == "'+str(self.root/'data')+'" ]]; then exit 1; fi\nexec /bin/cp "$@"\n')
        result=self.run_install(); self.assertNotEqual(result.returncode,0)
        calls=(self.base/'services.log').read_text()
        self.assertIn('stop kadian',calls); self.assertIn('start kadian',calls)
        self.assertEqual((self.root/'app/old.txt').read_text(),'old app')
        self.assertFalse((self.root/'app/frontend').exists())

    def test_path_traversal_rejected_before_stopping_service(self):
        self.bundle(unsafe=True)
        self.assertNotEqual(self.run_install().returncode,0)
        self.assertFalse((self.base/'services.log').exists())
        self.assertFalse((self.base/'outside.txt').exists())

    def test_invalid_nginx_restores_all_configs_and_keeps_data(self):
        original=self.site.read_bytes(); self.bundle(broken=True)
        result=self.run_install(); self.assertNotEqual(result.returncode,0)
        self.assertEqual(self.site.read_bytes(),original)
        self.assertEqual((self.base/'systemd/kadian.service').read_text(),'old service')
        self.assertEqual((self.nginx/'snippets/kadian.conf').read_text(),'old snippet')
        self.assertEqual((self.nginx/'conf.d/kadian-limit.conf').read_text(),'old limit')
        self.assertEqual((self.root/'data/learning.db-wal').read_text(),'private wal')
        self.assertIn('stop kadian',(self.base/'services.log').read_text())

if __name__ == '__main__': unittest.main()
