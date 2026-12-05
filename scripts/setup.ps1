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
