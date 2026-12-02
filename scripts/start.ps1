param([switch]$Lan, [switch]$NoBrowser, [int]$Port = 8765)
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path $PSScriptRoot -Parent
Set-Location -LiteralPath $projectRoot
$pythonExe = Join-Path $projectRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $pythonExe)) {
    throw 'Please run scripts\setup.ps1 once to install project dependencies.'
}
if (-not (Test-Path -LiteralPath (Join-Path $projectRoot 'frontend\dist\index.html'))) {
    Push-Location -LiteralPath (Join-Path $projectRoot 'frontend')
    try { & npm.cmd run build; if ($LASTEXITCODE -ne 0) { throw 'Frontend build failed.' } } finally { Pop-Location }
}
$envPath = Join-Path $projectRoot '.env'
if (Test-Path -LiteralPath $envPath) {
    foreach ($line in Get-Content -LiteralPath $envPath -Encoding UTF8) {
        if ($line -match '^(DATA_DIR|DATABASE_URL|REDIS_URL|OLLAMA_URL|OLLAMA_MODEL|SEMANTIC_ENABLED|CORS_ORIGINS)=(.*)$') {
            [Environment]::SetEnvironmentVariable($Matches[1], $Matches[2].Trim().Trim('"').Trim("'"), 'Process')
        }
    }
}
$outputDir = Join-Path $projectRoot 'output'
New-Item -ItemType Directory -Path $outputDir -Force | Out-Null
# Reconfigure only a server previously launched by this project when its mode differs.
$statePath = Join-Path $outputDir 'processes.json'
if (Test-Path -LiteralPath $statePath) {
    $previous = Get-Content -LiteralPath $statePath -Raw -Encoding UTF8 | ConvertFrom-Json
    if ($previous.project -eq $projectRoot -and $previous.port -eq $Port -and ([bool]$previous.lan -ne [bool]$Lan)) {
        & (Join-Path $PSScriptRoot 'stop.ps1')
    }
}
$env:PYTHONIOENCODING = 'utf-8'
if (-not $env:OLLAMA_URL) { $env:OLLAMA_URL = 'http://127.0.0.1:11435' }
if (-not $env:OLLAMA_MODEL) { $env:OLLAMA_MODEL = 'qwen2.5:3b' }
if (-not $env:SEMANTIC_ENABLED) { $env:SEMANTIC_ENABLED = '1' }
$ollamaExe = Join-Path $env:LOCALAPPDATA 'Programs\Ollama\ollama.exe'
$ollamaPid = $null
if ($env:SEMANTIC_ENABLED -eq '1' -and $env:OLLAMA_URL -eq 'http://127.0.0.1:11435' -and (Test-Path -LiteralPath $ollamaExe)) {
    $ollamaReady = $false
    try { $null = Invoke-RestMethod "$($env:OLLAMA_URL)/api/tags" -TimeoutSec 2; $ollamaReady = $true } catch {}
    if (-not $ollamaReady) {
        $env:OLLAMA_HOST = '127.0.0.1:11435'
        $ollamaProcess = Start-Process -FilePath $ollamaExe -ArgumentList 'serve' -WindowStyle Hidden -RedirectStandardOutput (Join-Path $outputDir 'ollama.out.log') -RedirectStandardError (Join-Path $outputDir 'ollama.err.log') -PassThru
        $ollamaPid = $ollamaProcess.Id
    }
}
$url = "http://127.0.0.1:$Port"
$alreadyRunning = $false
try {
    $status = Invoke-RestMethod "$url/api/health" -TimeoutSec 2
    if ($status.version -eq '1.0.0' -and $status.retention_days -eq 30) { $alreadyRunning = $true }
} catch {}
if ($alreadyRunning -and $Lan -and -not (Test-Path -LiteralPath $statePath)) { throw 'An unmanaged server is already on this port. Stop it first, or choose another -Port for LAN access.' }
if (-not $alreadyRunning) {
    $listenHost = if ($Lan) { '0.0.0.0' } else { '127.0.0.1' }
    $process = Start-Process -FilePath $pythonExe -ArgumentList '-m','uvicorn','coach.main:app','--host',$listenHost,'--port',"$Port" -WorkingDirectory (Join-Path $projectRoot 'backend') -WindowStyle Hidden -RedirectStandardOutput (Join-Path $outputDir 'server.out.log') -RedirectStandardError (Join-Path $outputDir 'server.err.log') -PassThru
    @{ server = $process.Id; ollama = $ollamaPid; port = $Port; lan = [bool]$Lan; project = $projectRoot } | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $outputDir 'processes.json') -Encoding UTF8
    for ($i = 0; $i -lt 35; $i++) {
        try { $null = Invoke-RestMethod "$url/api/health" -TimeoutSec 2; $alreadyRunning = $true; break } catch { Start-Sleep -Milliseconds 500 }
    }
}
if (-not $alreadyRunning) { throw 'Server did not start. Check output\server.err.log, or use another -Port.' }
Write-Host "Kadian Coach is ready: $url" -ForegroundColor Green
if ($Lan) {
    Write-Host 'Android: connect the phone to the same Wi-Fi, then use one of these addresses:'
    Get-NetIPAddress -AddressFamily IPv4 -ErrorAction SilentlyContinue | Where-Object { $_.IPAddress -notlike '127.*' -and $_.IPAddress -notlike '169.254.*' } | ForEach-Object { Write-Host "http://$($_.IPAddress):$Port" }
    Write-Host 'If Windows Firewall asks, allow access on your private network.'
}
if (-not $NoBrowser) { Start-Process $url }
