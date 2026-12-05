param([switch]$SkipOCR)
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path $PSScriptRoot -Parent
Set-Location -LiteralPath $projectRoot
$env:UV_CACHE_DIR = Join-Path $projectRoot '.cache\uv'
$env:npm_config_cache = Join-Path $projectRoot '.cache\npm'
if (-not (Get-Command node -ErrorAction SilentlyContinue) -or -not (Get-Command npm.cmd -ErrorAction SilentlyContinue)) { throw 'Install Node.js 22.12+ (including npm) first.' }
& node -e "if (Number(process.versions.node.split('.')[0]) < 22 || (Number(process.versions.node.split('.')[0]) === 22 && Number(process.versions.node.split('.')[1]) < 12)) process.exit(1)"
if ($LASTEXITCODE -ne 0) { throw 'Node.js 22.12+ is required.' }
if (-not (Test-Path -LiteralPath '.venv\Scripts\python.exe')) {
    if (Get-Command uv -ErrorAction SilentlyContinue) { & uv venv .venv --python 3.12 }
    elseif (Get-Command py -ErrorAction SilentlyContinue) { & py -3.12 -m venv .venv }
    elseif (Get-Command python -ErrorAction SilentlyContinue) {
        & python -c "import sys; sys.exit(0 if sys.version_info[:2] == (3,12) else 1)"
        if ($LASTEXITCODE -ne 0) { throw 'Python 3.12 is required. Install uv or select a Python 3.12 interpreter.' }
        & python -m venv .venv
    }
    else { throw 'Install Python 3.12 or uv first, then run this script again.' }
    if ($LASTEXITCODE -ne 0) { throw 'Python environment creation failed.' }
}
$pythonExe = Join-Path $projectRoot '.venv\Scripts\python.exe'
& $pythonExe -c "import sys; sys.exit(0 if sys.version_info[:2] == (3,12) else 1)"
if ($LASTEXITCODE -ne 0) { throw 'Existing .venv is not Python 3.12. Rename it and run setup again; keep data/ intact.' }
$requirements = @('-r', 'backend\requirements.txt')
if (-not $SkipOCR) { $requirements += @('-r', 'backend\requirements-ocr.txt') }
if (Get-Command uv -ErrorAction SilentlyContinue) {
    & uv pip install --python $pythonExe @requirements
    if ($LASTEXITCODE -ne 0) { throw 'Backend installation failed.' }
    & uv pip check --python $pythonExe
    if ($LASTEXITCODE -ne 0) { throw 'Backend dependency validation failed.' }
} else {
    & $pythonExe -m ensurepip --upgrade
    if ($LASTEXITCODE -ne 0) { throw 'pip bootstrap failed.' }
    & $pythonExe -m pip install @requirements
    if ($LASTEXITCODE -ne 0) { throw 'Backend installation failed.' }
    & $pythonExe -m pip check
    if ($LASTEXITCODE -ne 0) { throw 'Backend dependency validation failed.' }
}
Push-Location frontend
try {
    & npm.cmd ci
    if ($LASTEXITCODE -ne 0) { throw 'Frontend installation failed.' }
    & npm.cmd run build
    if ($LASTEXITCODE -ne 0) { throw 'Frontend build failed.' }
} finally { Pop-Location }
Write-Host 'Ready. Run scripts\start.ps1 to open the project.'
