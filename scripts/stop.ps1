$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path $PSScriptRoot -Parent
$statePath = Join-Path $projectRoot 'output\processes.json'
if (-not (Test-Path -LiteralPath $statePath)) { Write-Host 'No project-managed process is recorded.'; exit 0 }
$state = Get-Content -LiteralPath $statePath -Raw -Encoding UTF8 | ConvertFrom-Json
if ($state.project -ne $projectRoot) { throw 'Process record belongs to another project.' }
function Stop-ProjectTree([int]$ProcessId) {
    $process = Get-CimInstance Win32_Process -Filter "ProcessId=$ProcessId" -ErrorAction SilentlyContinue
    if (-not $process) { return }
    if ($process.CommandLine -notmatch 'coach.main:app|ollama.*serve') { Write-Host 'Skipped a reused process ID.'; return }
    $children = Get-CimInstance Win32_Process -Filter "ParentProcessId=$ProcessId" -ErrorAction SilentlyContinue
    foreach ($child in $children) {
        if ($child.CommandLine -match 'coach.main:app|ollama.*runner') { Stop-Process -Id $child.ProcessId -ErrorAction SilentlyContinue }
    }
    Stop-Process -Id $ProcessId -ErrorAction SilentlyContinue
}
if ($state.server) { Stop-ProjectTree ([int]$state.server) }
if ($state.ollama) { Stop-ProjectTree ([int]$state.ollama) }
Remove-Item -LiteralPath $statePath
Write-Host 'Project services stopped.'
