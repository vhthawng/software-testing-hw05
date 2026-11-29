param([Parameter(Mandatory)][string]$SessionFile, [string]$PythonPath)
$ErrorActionPreference = 'Stop'
$projectRoot = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\..'))
$sessionPath = (Resolve-Path -LiteralPath $SessionFile).Path
$runtimeRoot = Join-Path $projectRoot 'performance\runtime'
if (-not $sessionPath.StartsWith($runtimeRoot + '\', [StringComparison]::OrdinalIgnoreCase)) { throw 'Session must belong to this project runtime directory.' }
$session = Get-Content -LiteralPath $sessionPath -Raw | ConvertFrom-Json
if ($session.status -eq 'stopped') { Write-Output 'Session already stopped.'; exit 0 }
$ownedProcess = Get-Process -Id $session.pid -ErrorAction Stop
$details = Get-CimInstance Win32_Process -Filter "ProcessId = $($session.pid)"
if ($ownedProcess.StartTime.ToUniversalTime().Ticks -ne ([DateTime]$session.started_at_utc).ToUniversalTime().Ticks -or -not $details.CommandLine.Contains($session.server)) { throw 'PID ownership changed; refusing to stop this process.' }
if (-not $PythonPath) { $PythonPath = (Get-Content -LiteralPath (Join-Path $projectRoot 'performance\config\machine.local.json') -Raw | ConvertFrom-Json).python }
$snapshotFile = Join-Path (Split-Path $sessionPath) ('before-stop-' + (Get-Date -Format 'yyyyMMdd-HHmmss-fff') + '.sqlite')
& $PythonPath -B -X utf8 (Join-Path $PSScriptRoot 'phase1_data.py') snapshot --output $snapshotFile | Set-Content -LiteralPath ($snapshotFile + '.summary.json') -Encoding utf8
if ($LASTEXITCODE -ne 0) { throw 'Snapshot failed; backend remains running.' }
Stop-Process -Id $session.pid -ErrorAction Stop
Wait-Process -Id $session.pid -Timeout 10 -ErrorAction SilentlyContinue
$session.status = 'stopped'
$session | Add-Member -NotePropertyName stopped_at_utc -NotePropertyValue ([DateTime]::UtcNow.ToString('o')) -Force
$session | ConvertTo-Json | Set-Content -LiteralPath $sessionPath -Encoding utf8
$session | ConvertTo-Json
