param(
    [Parameter(Mandatory)][ValidateSet('load','stress','spike')][string]$Kind,
    [switch]$InspectOnly
)
$ErrorActionPreference = 'Stop'
$demoRoot = $PSScriptRoot
$toolsDir = Join-Path $demoRoot 'performance/tools'
$python = (Get-Content (Join-Path $demoRoot 'performance/config/machine.local.json') -Raw | ConvertFrom-Json).python
if (-not (Test-Path -LiteralPath $python)) { throw 'Python runtime missing; update performance/config/machine.local.json.' }
if ($InspectOnly) {
    & k6 inspect (Join-Path $demoRoot "performance/scripts/$Kind.js")
    if ($LASTEXITCODE -ne 0) { throw 'k6 inspect failed.' }
    return
}
$runtimeDir = Join-Path $demoRoot 'performance/runtime'
New-Item -ItemType Directory -Path $runtimeDir -Force | Out-Null
$lock = $null
try {
    $lock = [IO.File]::Open((Join-Path $runtimeDir 'video-demo.lock'), 'OpenOrCreate', 'ReadWrite', 'None')
    $activeK6 = Get-CimInstance Win32_Process -Filter "Name = 'k6.exe'" | Where-Object { $_.CommandLine -and $_.CommandLine.Contains($demoRoot) }
    if ($activeK6) { throw 'A k6 run in this worktree is already active; backend was not reset.' }
    $listener = @(Get-NetTCPConnection -LocalPort 3002 -State Listen -ErrorAction SilentlyContinue)
    if ($listener.Count) {
        $ownerIds = @($listener.OwningProcess | Select-Object -Unique)
        if ($ownerIds.Count -ne 1) { throw 'Unexpected port ownership; refusing reset.' }
        $ownedSession = Get-ChildItem -LiteralPath $runtimeDir -Filter session.json -Recurse | Where-Object {
            $record = Get-Content -LiteralPath $_.FullName -Raw | ConvertFrom-Json
            $record.status -eq 'ready' -and $record.pid -eq $ownerIds[0]
        } | Select-Object -First 1
        if (-not $ownedSession) { throw 'Port 3002 belongs to an unknown session; no process was stopped.' }
        # Stop-Sut verifies PID start time and server path, then snapshots before stopping.
        & (Join-Path $toolsDir 'Stop-Sut.ps1') -SessionFile $ownedSession.FullName | Out-Host
    }
    $runId = 'video-' + $Kind + '-' + (Get-Date -Format 'yyyyMMdd-HHmmss-fff')
    & (Join-Path $toolsDir 'Start-Sut.ps1') -SessionName $runId | Out-Host
    $sessionFile = Join-Path $runtimeDir "$runId/session.json"
    & (Join-Path $toolsDir 'Invoke-OptimizedRun.ps1') -SessionFile $sessionFile -Kind $Kind -RunId $runId | Out-Host
    $runDir = Join-Path $demoRoot "results/$runId"
    $metadata = Get-Content (Join-Path $runDir 'run-metadata.json') -Raw | ConvertFrom-Json
    & $python -B -X utf8 (Join-Path $toolsDir 'phase1_data.py') snapshot --output (Join-Path $runDir 'after.sqlite') | Out-Host
    if ($LASTEXITCODE -ne 0) { throw 'Post-run snapshot failed; raw remains preserved.' }
    $archiveCode = @'
import gzip, shutil, sys
from pathlib import Path
d = Path(sys.argv[1])
with (d/'raw.ndjson').open('rb') as src, gzip.open(d/'raw.ndjson.gz', 'wb') as dst:
    shutil.copyfileobj(src, dst)
'@
    & $python -B -X utf8 -c $archiveCode $runDir
    if ($LASTEXITCODE -ne 0) { throw 'Raw archive failed; original remains preserved.' }
    if (Test-Path (Join-Path $runDir 'summary.json')) {
        & $python -B -X utf8 (Join-Path $toolsDir "summarize_$Kind.py") $runDir | Set-Content (Join-Path $runDir 'analysis-console.json') -Encoding utf8
        if ($LASTEXITCODE -ne 0) { throw 'Analysis failed; raw and native dashboard remain preserved.' }
    }
    Write-Host "Results: $runDir"
    Write-Host "Native dashboard: $runDir/k6-dashboard.html"
    Write-Host "Analysis report: $runDir/report/index.html"
    Write-Host "Actual k6 exit: $($metadata.exit_code); safety stop: $($metadata.safety_stop)"
    if ($null -eq $metadata.exit_code) { exit 1 }
    exit ([int]$metadata.exit_code)
} finally {
    if ($lock) { $lock.Dispose() }
}
