param([string]$PythonPath, [string]$SessionName = ('session-' + (Get-Date -Format 'yyyyMMdd-HHmmss-fff')))
$ErrorActionPreference = 'Stop'
$projectRoot = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\..'))
if ($SessionName -notmatch '^[a-zA-Z0-9_-]+$') { throw 'Invalid session name.' }
if (-not $PythonPath) { $PythonPath = (Get-Content -LiteralPath (Join-Path $projectRoot 'performance\config\machine.local.json') -Raw | ConvertFrom-Json).python }
if (-not (Test-Path -LiteralPath $PythonPath)) { throw 'Provide -PythonPath pointing to a real Python interpreter.' }
$existing = Get-NetTCPConnection -LocalPort 3002 -State Listen -ErrorAction SilentlyContinue
if ($existing) { throw 'Port 3002 is already occupied; no process has been stopped or database reset.' }
$sessionDir = Join-Path $projectRoot "performance\runtime\$SessionName"
if (Test-Path -LiteralPath $sessionDir) { throw 'Session directory already exists.' }
New-Item -ItemType Directory -Path $sessionDir -Force | Out-Null
$backupFile = Join-Path $sessionDir 'before-start.sqlite'
& $PythonPath -B -X utf8 (Join-Path $PSScriptRoot 'phase1_data.py') snapshot --output $backupFile | Set-Content -LiteralPath (Join-Path $sessionDir 'before-start-summary.json') -Encoding utf8
if ($LASTEXITCODE -ne 0) { throw 'Snapshot failed; backend has not been started.' }
$serverFile = Join-Path $projectRoot 'eshop-sut\backend\server.js'
$nodeFile = (Get-Command node.exe -ErrorAction Stop).Source
$backendProcess = Start-Process -FilePath $nodeFile -ArgumentList @(('"' + $serverFile + '"')) -WorkingDirectory (Split-Path $serverFile) -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $sessionDir 'backend.stdout.log') -RedirectStandardError (Join-Path $sessionDir 'backend.stderr.log')
$backendProcess.Refresh()
$session = [ordered]@{ pid = $backendProcess.Id; started_at_utc = $backendProcess.StartTime.ToUniversalTime().ToString('o'); server = $serverFile; session_directory = $sessionDir; status = 'starting' }
$session | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $sessionDir 'session.json') -Encoding utf8
$ready = $false
for ($attempt = 0; $attempt -lt 60; $attempt++) {
    $backendProcess.Refresh()
    if ($backendProcess.HasExited) { throw "Backend exited. Read logs in $sessionDir" }
    try {
        $products = Invoke-RestMethod -Uri 'http://127.0.0.1:3002/api/products' -TimeoutSec 2
        $categories = Invoke-RestMethod -Uri 'http://127.0.0.1:3002/api/categories' -TimeoutSec 2
        if ($products.Count -eq 5 -and $categories.Count -eq 3) { $ready = $true; break }
    } catch { }
    Start-Sleep -Milliseconds 500
}
if (-not $ready) { throw "Seed readiness failed. Inspect session $sessionDir before retrying." }
$session.status = 'ready'
$session | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $sessionDir 'session.json') -Encoding utf8
$session | ConvertTo-Json
