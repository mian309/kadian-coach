function Get-ProcessIdentity([int]$ProcessId) {
    $item = Get-CimInstance Win32_Process -Filter "ProcessId=$ProcessId" -ErrorAction SilentlyContinue
    if (-not $item) { return $null }
    return @{ id = $ProcessId; created = $item.CreationDate.ToUniversalTime().ToString('o'); command = $item.CommandLine }
}
function Test-ProcessIdentity($Record) {
    if (-not $Record -or -not $Record.id -or -not $Record.created -or -not $Record.command) { return $false }
    $current = Get-ProcessIdentity ([int]$Record.id)
    return ($current -and $current.created -eq $Record.created -and $current.command -ceq $Record.command)
}
function Stop-OwnedProcess($Record) {
    if (-not $Record -or -not (Test-ProcessIdentity $Record)) { return }
    $children = @(Get-CimInstance Win32_Process -Filter "ParentProcessId=$($Record.id)" -ErrorAction SilentlyContinue |
        Where-Object { $_.CommandLine -match 'coach.main:app|ollama.*runner' } |
        ForEach-Object { Get-ProcessIdentity $_.ProcessId })
    foreach ($child in $children) { Stop-OwnedProcess $child }
    if (Test-ProcessIdentity $Record) { Stop-Process -Id $Record.id -ErrorAction Stop }
}
function Read-ProjectState([string]$Path, [string]$Project) {
    if (-not (Test-Path -LiteralPath $Path)) { return $null }
    $state = Get-Content -LiteralPath $Path -Raw -Encoding UTF8 | ConvertFrom-Json
    if (-not $state.schema) {
        $alive = @($state.server, $state.ollama) | Where-Object { $_ -and (Get-ProcessIdentity ([int]$_)) }
        if (-not $alive) {
            Move-Item -LiteralPath $Path -Destination ($Path + '.legacy-' + [Guid]::NewGuid().ToString('N'))
            Write-Host 'Archived an expired legacy process record; no process was stopped.'
            return $null
        }
    }
    if ($state.project -ne $Project -or $state.schema -ne 2) {
        throw 'Unrecognized process record. Check recorded processes manually before removing output\processes.json; no process was stopped.'
    }
    return $state
}
function Test-CoachHealth([string]$Url) {
    try {
        $health = Invoke-RestMethod "$Url/api/health" -TimeoutSec 2
        return ($health.ok -eq $true -and $health.retention_days -eq 30 -and $health.storage)
    } catch { return $false }
}
