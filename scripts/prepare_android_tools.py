"""Project-local Android build prerequisites, official archives with checksums."""
import hashlib
import json
from pathlib import Path
import xml.etree.ElementTree as ET
import zipfile
import requests

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / '.tools'
TOOLS.mkdir(exist_ok=True)

def download(url, name, digest=None, algo='sha256'):
    target = TOOLS / name
    if target.exists() and (not digest or hashlib.new(algo, target.read_bytes()).hexdigest() == digest):
        return target
    print('Downloading ' + name, flush=True)
    response = requests.get(url, stream=True, timeout=(30, 180))
    response.raise_for_status()
    with target.open('wb') as output:
        for chunk in response.iter_content(1024*1024):
            output.write(chunk)
    if digest and hashlib.new(algo, target.read_bytes()).hexdigest() != digest:
        raise RuntimeError('Checksum mismatch for ' + name)
    print(f'Downloaded {name}: {target.stat().st_size//1024//1024} MiB', flush=True)
    return target

def extract(archive, dest):
    dest.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(archive) as z:
        for info in z.infolist():
            resolved = (dest / info.filename).resolve()
            if not resolved.is_relative_to(dest.resolve()): raise ValueError('Invalid archive path')
        z.extractall(dest)

jdk = TOOLS / 'jdk'
if not list(jdk.glob('*/bin/javac.exe')):
    response = requests.get('https://api.adoptium.net/v3/assets/latest/17/hotspot', params={'architecture': 'x64', 'image_type': 'jdk', 'os': 'windows', 'vendor': 'eclipse'}, timeout=60)
    response.raise_for_status()
    package = response.json()[0]['binary']['package']
    extract(download(package['link'], 'jdk17.zip', package['checksum']), jdk)

print('Reading official Android SDK repository metadata...', flush=True)
response = requests.get('https://dl.google.com/android/repository/repository2-1.xml', timeout=60)
response.raise_for_status()
xml = ET.fromstring(response.content)
for element in xml.iter(): element.tag = element.tag.split('}')[-1]
for package_id, destination in [('platforms;android-35', 'platform'), ('build-tools;35.0.0', 'build-tools')]:
    dest = TOOLS / destination
    marker = 'android.jar' if destination == 'platform' else 'aapt.exe'
    if list(dest.rglob(marker)): continue
    package = next(p for p in xml.findall('remotePackage') if p.get('path') == package_id)
    archive = next(a for a in package.findall('./archives/archive') if a.findtext('host-os') in (None, 'windows'))
    complete = archive.find('complete')
    url = 'https://dl.google.com/android/repository/' + complete.findtext('url')
    extract(download(url, destination + '.zip', complete.findtext('checksum'), 'sha1'), dest)
paths = {'jdk': str(next(jdk.glob('*/bin/javac.exe')).parent.parent), 'platform': str(next((TOOLS/'platform').rglob('android.jar')).parent), 'build_tools': str(next((TOOLS/'build-tools').rglob('aapt.exe')).parent)}
(TOOLS/'android-paths.json').write_text(json.dumps(paths, indent=2), encoding='utf-8')
print(json.dumps(paths), flush=True)
