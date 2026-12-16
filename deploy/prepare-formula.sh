#!/usr/bin/env bash
# Stage the optional offline formula runtime. Does not start or restart any service.
set -euo pipefail
here="$(cd -- "$(dirname -- "$0")" && pwd)"
base=/opt/kadian
py="$base/venv/bin/python"
target="$base/formula/1161"
source_dir="$(cd -- "${1:?Pass a directory with pinned wheels and models/}" && pwd)"
test ! -e "$target" || { echo "Existing runtime at $target, refusing to replace it" >&2; exit 1; }
"$py" -c 'import sys,platform; assert sys.version_info[:2]==(3,12) and platform.machine()=="x86_64"'
(cd "$source_dir/models" && sha256sum --check "$here/formula-models.sha256")
install -d -m 0750 -o root -g kadian "$base/formula"
scratch=$(mktemp -d "$base/formula/build.XXXXXXXX")
umask 0022
"$py" -m pip install --no-index --find-links "$source_dir" --disable-pip-version-check \
  --target "$scratch" --no-deps --only-binary=:all: --no-cache-dir --no-compile --require-hashes \
  -r "$here/requirements-formula-linux.txt"
dest="$scratch/rapid_latex_ocr/models"
install -d -m 0755 "$dest"
while read -r hash name; do
  install -m 0644 "$source_dir/models/$name" "$dest/$name"
done < "$here/formula-models.sha256"
(cd "$dest" && sha256sum --check "$here/formula-models.sha256")
chgrp kadian "$scratch"
chmod 0750 "$scratch"
mv -T --no-clobber "$scratch" "$target"
test ! -d "$scratch"
echo "Prepared $target. No services have been changed."
