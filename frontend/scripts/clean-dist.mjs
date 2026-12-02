import { existsSync, realpathSync, rmSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { execFileSync } from 'node:child_process';

const root = realpathSync(resolve(dirname(fileURLToPath(import.meta.url)), '..'));
const target = resolve(root, 'dist');
if (existsSync(target)) {
  if (realpathSync(target) !== target || dirname(target) !== root) {
    throw new Error('Refusing to clean an unexpected output directory');
  }
  // Only generated frontend artifacts in this project's exact dist directory.
  if (process.platform === 'win32') {
    const literal = "'" + target.replaceAll("'", "''") + "'";
    execFileSync('powershell.exe', ['-NoProfile', '-NonInteractive', '-Command',
      `$ErrorActionPreference='Stop'; Remove-Item -LiteralPath ${literal} -Recurse -Force`],
      { windowsHide: true, stdio: 'pipe' });
  } else {
    rmSync(target, { recursive: true, force: true });
  }
  if (existsSync(target)) throw new Error('Previous frontend output was not removed');
}
