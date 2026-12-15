param([switch]$Lan, [switch]$NoBrowser, [ValidateRange(1,65535)][int]$Port = 8765)
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path $PSScriptRoot -Parent
Set-Location -LiteralPath $projectRoot
. (Join-Path $PSScriptRoot 'process-common.ps1')
$pythonExe = Join-Path $projectRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $pythonExe)) { throw 'Run scripts\setup.ps1 first.' }
$outputDir = Join-Path $projectRoot 'output'
New-Item -ItemType Directory -Path $outputDir -Force | Out-Null
$guard = [IO.File]::Open((Join-Path $outputDir 'lifecycle.lock'), 'OpenOrCreate', 'ReadWrite', 'None')
$newServer = $null
$newOllama = $null
$existingUniportKey = $env:UNIPORT_API_KEY
try {
    # Only pass the cloud credential to the API, never to the builder or local model.
    [Environment]::SetEnvironmentVariable('UNIPORT_API_KEY', $null, 'Process')
    $statePath = Join-Path $outputDir 'processes.json'
    $previous = Read-ProjectState $statePath $projectRoot
    $url = "http://127.0.0.1:$Port"
    if ($previous -and (Test-ProcessIdentity $previous.server) -and $previous.port -eq $Port -and [bool]$previous.lan -eq [bool]$Lan) {
        if (-not (Test-CoachHealth $url)) { throw 'Managed server is not healthy. Run stop.ps1, inspect output\server.err.log, then retry.' }
        Write-Host "Kadian Coach is already running: $url"
        if (-not $NoBrowser) { Start-Process $url }
        return
    }
    $probe = New-Object Net.Sockets.TcpClient
    try { $probe.Connect('127.0.0.1', $Port); $occupied = $true } catch { $occupied = $false } finally { $probe.Dispose() }
    $switchingMode = $previous -and $previous.port -eq $Port -and (Test-ProcessIdentity $previous.server)
    if ($occupied -and -not $switchingMode) { throw "Port $Port is occupied by an unmanaged service. Choose another -Port." }
    if (-not (Test-Path -LiteralPath 'frontend\dist\index.html')) {
        Push-Location frontend
        try { & npm.cmd run build; if ($LASTEXITCODE -ne 0) { throw 'Frontend build failed. Run setup.ps1 first.' } } finally { Pop-Location }
    }
    $envPath = Join-Path $projectRoot '.env'
    if (Test-Path -LiteralPath $envPath) {
        foreach ($line in Get-Content -LiteralPath $envPath -Encoding UTF8) {
            if ($line -match '^(DATA_DIR|DATABASE_URL|REDIS_URL|OLLAMA_URL|OLLAMA_MODEL|SEMANTIC_ENABLED|CORS_ORIGINS)=(.*)$') {
                [Environment]::SetEnvironmentVariable($Matches[1], $Matches[2].Trim().Trim('"').Trim("'"), 'Process')
            }
        }
    }
    if ($env:DATA_DIR -and -not [IO.Path]::IsPathRooted($env:DATA_DIR)) {
        $preferred = [IO.Path]::GetFullPath((Join-Path $projectRoot $env:DATA_DIR))
        $legacy = [IO.Path]::GetFullPath((Join-Path (Join-Path $projectRoot 'backend') $env:DATA_DIR))
        if ((Test-Path -LiteralPath $legacy) -and (Test-Path -LiteralPath $preferred)) {
            throw 'Both legacy backend-relative and project-relative DATA_DIR exist. Set an explicit absolute DATA_DIR; no existing service was stopped.'
        }
        if (Test-Path -LiteralPath $legacy) {
            $env:DATA_DIR = $legacy
            Write-Host 'Using the existing backend-relative data directory. Set an absolute DATA_DIR to make this explicit.'
        } else { $env:DATA_DIR = $preferred }
    }
    if ($previous) {
        Stop-OwnedProcess $previous.server
        Stop-OwnedProcess $previous.ollama
        Remove-Item -LiteralPath $statePath
    }
    $env:PYTHONIOENCODING = 'utf-8'
    if (-not $env:OLLAMA_URL) { $env:OLLAMA_URL = 'http://127.0.0.1:11435' }
    if (-not $env:OLLAMA_MODEL) { $env:OLLAMA_MODEL = 'qwen2.5:3b' }
    if (-not $env:SEMANTIC_ENABLED) { $env:SEMANTIC_ENABLED = '0' }
    $ollamaExe = Join-Path $env:LOCALAPPDATA 'Programs\Ollama\ollama.exe'
    if ($env:SEMANTIC_ENABLED -eq '1' -and $env:OLLAMA_URL -eq 'http://127.0.0.1:11435' -and (Test-Path -LiteralPath $ollamaExe)) {
        $ready = $false
        try { $null = Invoke-RestMethod "$($env:OLLAMA_URL)/api/tags" -TimeoutSec 2; $ready = $true } catch {}
        if (-not $ready) {
            $env:OLLAMA_HOST = '127.0.0.1:11435'
            $process = Start-Process -FilePath $ollamaExe -ArgumentList 'serve' -WindowStyle Hidden -RedirectStandardOutput (Join-Path $outputDir 'ollama.out.log') -RedirectStandardError (Join-Path $outputDir 'ollama.err.log') -PassThru
            $newOllama = Get-ProcessIdentity $process.Id
        }
    }
    [Environment]::SetEnvironmentVariable('UNIPORT_API_KEY', $existingUniportKey, 'Process')
    if (Test-Path -LiteralPath $envPath) {
        foreach ($line in Get-Content -LiteralPath $envPath -Encoding UTF8) {
            if ($line -match '^(UNIPORT_API_KEY|KADIAN_CLOUD_REVIEW|KADIAN_REVIEW_MODEL|KADIAN_REVIEW_DAILY_LIMIT)=(.*)$') {
                [Environment]::SetEnvironmentVariable($Matches[1], $Matches[2].Trim().Trim('"').Trim("'"), 'Process')
            }
        }
    }
    $listenHost = if ($Lan) { '0.0.0.0' } else { '127.0.0.1' }
    $process = Start-Process -FilePath $pythonExe -ArgumentList '-m','uvicorn','coach.main:app','--host',$listenHost,'--port',"$Port" -WorkingDirectory (Join-Path $projectRoot 'backend') -WindowStyle Hidden -RedirectStandardOutput (Join-Path $outputDir 'server.out.log') -RedirectStandardError (Join-Path $outputDir 'server.err.log') -PassThru
    [Environment]::SetEnvironmentVariable('UNIPORT_API_KEY', $null, 'Process')
    $newServer = Get-ProcessIdentity $process.Id
    if (-not $newServer) { throw 'Server exited immediately. Check output\server.err.log.' }
    $ready = $false
    for ($i = 0; $i -lt 35; $i++) {
        if (-not (Test-ProcessIdentity $newServer)) { break }
        if (Test-CoachHealth $url) { $ready = $true; break }
        Start-Sleep -Milliseconds 500
    }
    if (-not $ready) { throw 'Server did not start. Check output\server.err.log.' }
    @{ schema = 2; server = $newServer; ollama = $newOllama; port = $Port; lan = [bool]$Lan; project = $projectRoot } | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath $statePath -Encoding UTF8
    $newServer = $null
    $newOllama = $null
    Write-Host "Kadian Coach is ready: $url" -ForegroundColor Green
    if ($Lan) {
        Get-NetIPAddress -AddressFamily IPv4 -ErrorAction SilentlyContinue | Where-Object { $_.IPAddress -notlike '127.*' -and $_.IPAddress -notlike '169.254.*' } | ForEach-Object { Write-Host "Android (same Wi-Fi): http://$($_.IPAddress):$Port" }
        Write-Host 'Allow Windows Firewall access only on your private network.'
    }
    if (-not $NoBrowser) { Start-Process $url }
} finally {
    [Environment]::SetEnvironmentVariable('UNIPORT_API_KEY', $existingUniportKey, 'Process')
    Stop-OwnedProcess $newServer
    Stop-OwnedProcess $newOllama
    $guard.Dispose()
}
