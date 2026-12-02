param([switch]$SkipOCR)
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path $PSScriptRoot -Parent
Set-Location -LiteralPath $projectRoot
$env:UV_CACHE_DIR = Join-Path $projectRoot '.cache\uv'
$env:npm_config_cache = Join-Path $projectRoot '.cache\npm'
if (-not (Test-Path -LiteralPath '.venv\Scripts\python.exe')) {
    if (Get-Command uv -ErrorAction SilentlyContinue) { & uv venv .venv --python 3.12 }
    elseif (Get-Command py -ErrorAction SilentlyContinue) { & py -3.12 -m venv .venv }
    else { throw 'Install Python 3.12 or uv first, then run this script again.' }
    if ($LASTEXITCODE -ne 0) { throw 'Python environment creation failed.' }
}
$pythonExe = Join-Path $projectRoot '.venv\Scripts\python.exe'
if (Get-Command uv -ErrorAction SilentlyContinue) {
    & uv pip install --python $pythonExe -r backend\requirements.txt
    if ($LASTEXITCODE -ne 0) { throw 'Backend installation failed.' }
    if (-not $SkipOCR) { & uv pip install --python $pythonExe -r backend\requirements-ocr.txt; if ($LASTEXITCODE -ne 0) { throw 'OCR installation failed.' } }
} else {
    & $pythonExe -m ensurepip --upgrade
    & $pythonExe -m pip install -r backend\requirements.txt
    if ($LASTEXITCODE -ne 0) { throw 'Backend installation failed.' }
    if (-not $SkipOCR) { & $pythonExe -m pip install -r backend\requirements-ocr.txt; if ($LASTEXITCODE -ne 0) { throw 'OCR installation failed.' } }
}
Push-Location frontend
try {
    & npm.cmd ci
    if ($LASTEXITCODE -ne 0) { throw 'Frontend installation failed.' }
    & npm.cmd run build
    if ($LASTEXITCODE -ne 0) { throw 'Frontend build failed.' }
} finally { Pop-Location }
Write-Host 'Ready. Run scripts\start.ps1 to open the project.'
