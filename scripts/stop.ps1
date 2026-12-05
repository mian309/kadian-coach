$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path $PSScriptRoot -Parent
. (Join-Path $PSScriptRoot 'process-common.ps1')
$outputDir = Join-Path $projectRoot 'output'
New-Item -ItemType Directory -Path $outputDir -Force | Out-Null
$guard = [IO.File]::Open((Join-Path $outputDir 'lifecycle.lock'), 'OpenOrCreate', 'ReadWrite', 'None')
try {
    $statePath = Join-Path $outputDir 'processes.json'
    $state = Read-ProjectState $statePath $projectRoot
    if ($state) {
        Stop-OwnedProcess $state.server
        Stop-OwnedProcess $state.ollama
        Remove-Item -LiteralPath $statePath
    }
    Write-Host 'Project services stopped. Learning data is preserved.'
} finally { $guard.Dispose() }
