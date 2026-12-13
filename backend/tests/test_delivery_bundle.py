"""Build from synthetic fixtures only. Never inspect or modify a learner's output."""
from io import BytesIO, TextIOWrapper
from pathlib import Path
import runpy
import shutil
import sys
from zipfile import ZipFile

import pytest


@pytest.fixture
def project(tmp_path):
    script = tmp_path / 'scripts/package_source.py'
    script.parent.mkdir()
    shutil.copy2(Path(__file__).resolve().parents[2] / 'scripts/package_source.py', script)
    return tmp_path


def seed(project, files):
    for name in files:
        path = project / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b'fixture')


def bundle(project):
    return project / 'output/卡点教练-源码.zip'


def build(project):
    runpy.run_path(str(project / 'scripts/package_source.py'), run_name='__main__')


def write_apk(project, assets):
    package = project / 'output/卡点教练-debug.apk'
    package.parent.mkdir(exist_ok=True)
    with ZipFile(package, 'w') as archive:
        for name, content in assets.items():
            archive.writestr('assets/web/' + name, content)


def test_archive_includes_reviewed_docs_and_excludes_local_runtime_files(project):
    public = {
        '.env.example', 'docs/solve-guides/review.png', 'docs/release.md', 'backend/coach/main.py',
        'frontend/dist/index.html', 'output/卡点教练-debug.apk',
    }
    private = {
        'backend/my-school/private/upload.png', 'backend/other/PRIVATE/worksheet.pdf',
        'android/release.jks', 'android/local.properties', 'output/playwright/my-notes.png',
        'output/browser-ui-cloud.log', 'output/backend-tests.log', 'frontend/.env.local',
        'output/ocr-smoke.json', 'scripts/my-key.p12', 'docs/reference/draft.pdf',
    }
    seed(project, public | private)
    write_apk(project, {'index.html': b'fixture'})
    build(project)
    with ZipFile(bundle(project)) as archive:
        assert archive.testzip() is None
        names = {name.removeprefix('卡点教练/') for name in archive.namelist()}
        assert public <= names
        assert not names.intersection(private)


def test_failed_pack_does_not_overwrite_last_good_archive(project, monkeypatch):
    seed(project, ['README.md', 'frontend/dist/index.html'])
    build(project)
    previous = bundle(project).read_bytes()
    original = ZipFile.write

    def fail_during_build(self, filename, *args, **kwargs):
        if Path(filename).name == 'index.html':
            raise OSError('synthetic disk failure')
        return original(self, filename, *args, **kwargs)

    monkeypatch.setattr(ZipFile, 'write', fail_during_build)
    with pytest.raises(OSError, match='synthetic disk failure'):
        build(project)
    assert bundle(project).read_bytes() == previous
    assert list(bundle(project).parent.iterdir()) == [bundle(project)]


def test_pack_succeeds_with_non_chinese_console(project, monkeypatch):
    seed(project, ['README.md'])
    with TextIOWrapper(BytesIO(), encoding='ascii') as stream:
        with monkeypatch.context() as patch:
            patch.setattr(sys, 'stdout', stream)
            build(project)
    assert bundle(project).is_file()


@pytest.mark.parametrize('assets', [
    {'index.html': b'previous build'},
    {'index.html': b'fixture', 'assets/obsolete.js': b'previous chunk'},
])
def test_apk_and_web_must_match_before_replacing_bundle(project, assets):
    seed(project, ['frontend/dist/index.html'])
    build(project)
    previous = bundle(project).read_bytes()
    write_apk(project, assets)
    with pytest.raises(ValueError, match='build_android.py'):
        build(project)
    assert bundle(project).read_bytes() == previous
