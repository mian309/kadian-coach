"""Create a shareable bundle with reviewed docs and builds, excluding local run data."""
from io import BytesIO
from pathlib import Path
from tempfile import NamedTemporaryFile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
target = ROOT / 'output/卡点教练-源码.zip'
included_roots = {'.github', 'backend', 'frontend', 'android', 'scripts', 'docs', 'evaluation', 'deploy'}
excluded_parts = {
    'node_modules', '__pycache__', '.pytest_cache', '.gradle', 'build', 'data', 'private',
    '.git', '.venv', '.cache', '.tools', '.playwright-cli',
}
root_files = {
    'README.md', 'Dockerfile', 'compose.yaml', '.env.example', '.gitignore', '.gitattributes',
    '.dockerignore', '启动项目.cmd', '停止项目.cmd', '手机联机启动.cmd',
}
excluded_suffixes = {
    '.pyc', '.keystore', '.jks', '.pfx', '.p12', '.tsbuildinfo', '.log', '.db', '.sqlite',
    '.sqlite3', '.pem', '.key',
}
database_sidecars = tuple(ext + sidecar for ext in ('.db', '.sqlite', '.sqlite3')
                          for sidecar in ('-wal', '-shm', '-journal'))


def is_link(path):
    return path.is_symlink() or path.is_junction()


def contents(folder):
    # Prune caches and private directories before descending. Inaccessible source files
    # should abort the candidate instead of publishing a silently incomplete archive.
    if not folder.is_dir() or is_link(folder):
        return
    for path in sorted(folder.iterdir()):
        name = path.name.casefold()
        if is_link(path) or name in excluded_parts or name in {'.env', 'local.properties'}:
            continue
        if name.startswith('.env.') and name != '.env.example':
            continue
        if path.is_dir():
            if path.relative_to(ROOT).as_posix().casefold() in {'docs/reference', 'android/app/src/main/assets'}:
                continue
            yield from contents(path)
        elif path.is_file() and path.suffix.casefold() not in excluded_suffixes and not name.endswith(database_sidecars):
            yield path


def files():
    for name in sorted(root_files):
        path = ROOT / name
        if path.is_file() and not is_link(path):
            yield path
    for name in sorted(included_roots):
        yield from contents(ROOT / name)
    # Reviewed acceptance evidence belongs in docs/. Raw screenshots and logs can
    # contain private work or refer to a previous version.
    apk = target.parent / '卡点教练-debug.apk'
    if apk.is_file() and not is_link(apk):
        yield apk


def check_bundled_apk(archive):
    # Compare the two copies inside the candidate, in case a rebuild happened
    # while the archive was being written.
    apk = '卡点教练/output/卡点教练-debug.apk'
    if apk not in archive.namelist():
        return
    prefix = '卡点教练/frontend/dist/'
    web = {'assets/web/' + name.removeprefix(prefix): name
           for name in archive.namelist() if name.startswith(prefix)}
    message = ('APK web assets do not match frontend/dist. Build the frontend, then run '
               'scripts/build_android.py or set the old debug APK aside for a source-only bundle.')
    try:
        with zipfile.ZipFile(BytesIO(archive.read(apk))) as app:
            assets = [name for name in app.namelist() if name.startswith('assets/web/') and not name.endswith('/')]
            if 'assets/web/index.html' not in web or len(assets) != len(web) or set(assets) != set(web):
                raise ValueError(message)
            if any(app.read(name) != archive.read(path) for name, path in web.items()):
                raise ValueError(message)
    except zipfile.BadZipFile as exc:
        raise ValueError(message) from exc


def package():
    target.parent.mkdir(exist_ok=True)
    if is_link(target.parent):
        raise ValueError('Expected output/ inside the project.')
    temporary = NamedTemporaryFile(dir=target.parent, suffix='.zip.tmp', delete=False)
    candidate = Path(temporary.name)
    try:
        # Reproducible tar archives may set mtime to 1970. Clamp it to the ZIP range.
        with temporary, zipfile.ZipFile(temporary, 'w', compression=zipfile.ZIP_DEFLATED,
                                        compresslevel=6, strict_timestamps=False) as archive:
            for path in files():
                archive.write(path, '卡点教练/' + path.relative_to(ROOT).as_posix())
            count = len(archive.filelist)
        with zipfile.ZipFile(candidate) as archive:
            if archive.testzip() is not None:
                raise zipfile.BadZipFile('Source archive failed its integrity check.')
            check_bundled_apk(archive)
        candidate.replace(target)
    finally:
        candidate.unlink(missing_ok=True)
    # Redirected output may use a Windows code page that cannot encode the ZIP name.
    print(f'Created source ZIP in output/ with {count} files, {target.stat().st_size:,} bytes. Local run evidence excluded.')


if __name__ == '__main__':
    package()
