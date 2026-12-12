"""Build a real debug-signed APK using official aapt, javac, D8 and apksigner.

No Gradle download is necessary for this dependency-free Android shell.
"""
import json
import os
from pathlib import Path
import shutil
import subprocess
import zipfile

ROOT = Path(__file__).resolve().parents[1]
paths = json.loads((ROOT/'.tools/android-paths.json').read_text(encoding='utf-8'))
jdk, platform, tools = (Path(paths[key]).resolve() for key in ('jdk', 'platform', 'build_tools'))
src = ROOT/'android/app/src/main'
build = ROOT/'android/build/manual'
output = ROOT/'output'
for directory in [build/'gen', build/'classes', build/'dex', output]:
    directory.mkdir(parents=True, exist_ok=True)
# Start from fresh generated intermediate APKs so no old archive entries survive.
# Keep the previous deliverable until signing succeeds.
if not build.resolve().is_relative_to(ROOT.resolve()):
    raise RuntimeError('Unexpected Android build directory')
for name in ('unsigned.apk', 'aligned.apk', 'signed.apk', 'signed.apk.idsig'):
    (build/name).unlink(missing_ok=True)
assets = src/'assets/web'
# This directory contains generated web build artifacts only. Verify its boundary first.
if assets.exists():
    if assets.resolve() != (ROOT/'android/app/src/main/assets/web').resolve() or not assets.resolve().is_relative_to(ROOT.resolve()):
        raise RuntimeError('Refusing to clean an unexpected asset directory')
    shutil.rmtree(assets)
assets.mkdir(parents=True, exist_ok=True)
shutil.copytree(ROOT/'frontend/dist', assets, dirs_exist_ok=True)
env = dict(os.environ, JAVA_HOME=str(jdk), PATH=str(jdk/'bin')+os.pathsep+os.environ.get('PATH', ''))

def run(args):
    print('Running ' + Path(str(args[0])).name, flush=True)
    # aapt's ZIP reader on Windows rejects non-ASCII absolute paths.
    # Every build input is inside ROOT, so ASCII relative paths avoid that limitation.
    command = [str(a.relative_to(ROOT)) if isinstance(a, Path) and a.is_relative_to(ROOT) else str(a) for a in args]
    subprocess.run(command, check=True, env=env, cwd=ROOT)

run([tools/'aapt.exe', 'package', '-f', '-M', src/'AndroidManifest.xml', '-S', src/'res', '-A', src/'assets', '-I', platform/'android.jar', '-F', build/'unsigned.apk', '-J', build/'gen'])
sources = [*src.rglob('*.java'), *(build/'gen').rglob('*.java')]
run([jdk/'bin/javac.exe', '-encoding', 'UTF-8', '-source', '8', '-target', '8', '-classpath', platform/'android.jar', '-d', build/'classes', *sources])
run([jdk/'bin/jar.exe', 'cf', build/'classes.jar', '-C', build/'classes', '.'])
run([jdk/'bin/java.exe', '-cp', tools/'lib/d8.jar', 'com.android.tools.r8.D8', '--min-api', '26', '--lib', platform/'android.jar', '--output', build/'dex', build/'classes.jar'])
with zipfile.ZipFile(build/'unsigned.apk', 'a', compression=zipfile.ZIP_DEFLATED) as apk:
    for dex in (build/'dex').glob('*.dex'): apk.write(dex, dex.name)
run([tools/'zipalign.exe', '-p', '-f', '4', build/'unsigned.apk', build/'aligned.apk'])
keystore = ROOT/'android/debug.keystore'
if not keystore.exists():
    run([jdk/'bin/keytool.exe', '-genkeypair', '-keystore', keystore, '-storepass', 'android', '-alias', 'androiddebugkey', '-keypass', 'android', '-keyalg', 'RSA', '-keysize', '2048', '-validity', '10000', '-dname', 'CN=KadianCoach Development,O=Student Project,C=CN'])
# Keep the candidate under an ASCII relative path until all checks pass.
apk_path = build/'signed.apk'
run([jdk/'bin/java.exe', '-jar', tools/'lib/apksigner.jar', 'sign', '--ks', keystore, '--ks-key-alias', 'androiddebugkey', '--ks-pass', 'pass:android', '--key-pass', 'pass:android', '--out', apk_path, build/'aligned.apk'])
run([jdk/'bin/java.exe', '-jar', tools/'lib/apksigner.jar', 'verify', '--verbose', apk_path])
metadata = subprocess.check_output([tools/'aapt.exe', 'dump', 'badging', apk_path.relative_to(ROOT)], cwd=ROOT).decode('utf-8')
web_version = json.loads((ROOT/'frontend/package.json').read_text(encoding='utf-8'))['version']
if "application-label:'卡点教练'" not in metadata.splitlines():
    raise RuntimeError('APK launcher label is missing or corrupted')
if f"versionName='{web_version}'" not in metadata.splitlines()[0]:
    raise RuntimeError('APK and frontend version do not match')
print(f'Verified launcher label and version {web_version}', flush=True)
with zipfile.ZipFile(apk_path) as apk:
    expected = {'assets/web/'+p.relative_to(assets).as_posix() for p in assets.rglob('*') if p.is_file()}
    actual = {name for name in apk.namelist() if name.startswith('assets/web/') and not name.endswith('/')}
    if actual != expected:
        raise RuntimeError('APK contains missing or stale web assets')
    for name in expected:
        if apk.read(name) != (assets/name.removeprefix('assets/web/')).read_bytes():
            raise RuntimeError('APK web asset does not match the current build')
deliverable = apk_path.replace(output/'卡点教练-debug.apk')
sidecar = apk_path.with_suffix('.apk.idsig')
published_sidecar = deliverable.with_suffix('.apk.idsig')
if sidecar.exists():
    sidecar.replace(published_sidecar)
else:
    published_sidecar.unlink(missing_ok=True)
print(f'APK built: {deliverable} ({deliverable.stat().st_size} bytes)', flush=True)
