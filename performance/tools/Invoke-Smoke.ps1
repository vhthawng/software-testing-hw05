param([Parameter(Mandatory)][string]$SessionFile, [string]$RunId = ('smoke-' + (Get-Date -Format 'yyyyMMdd-HHmmss')))
$ErrorActionPreference = 'Stop'
$projectRoot = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\..'))
if ($RunId -notmatch '^[a-zA-Z0-9_-]+$') { throw 'Invalid run ID.' }
$session = Get-Content -LiteralPath $SessionFile -Raw | ConvertFrom-Json
$backend = Get-Process -Id $session.pid -ErrorAction Stop
if ($backend.StartTime.ToUniversalTime().Ticks -ne ([DateTime]$session.started_at_utc).ToUniversalTime().Ticks) { throw 'Backend session PID changed.' }
$runDir = Join-Path $projectRoot "results\$RunId"
if (Test-Path -LiteralPath $runDir) { throw 'Run directory exists; refusing overwrite.' }
New-Item -ItemType Directory -Path $runDir | Out-Null
$k6File = (Get-Command k6.exe).Source
$scriptFile = Join-Path $projectRoot 'performance\scripts\smoke.js'
& $k6File inspect $scriptFile | Set-Content -LiteralPath (Join-Path $runDir 'effective-options.json') -Encoding utf8
if ($LASTEXITCODE -ne 0) { throw 'k6 inspect failed.' }
$meta = [ordered]@{ run_id = $RunId; type = 'real-eshop-smoke'; sut_revision = (git -C (Join-Path $projectRoot 'eshop-sut') rev-parse HEAD); script_revision = (git -C $projectRoot rev-parse HEAD); script_sha256 = (Get-FileHash -LiteralPath $scriptFile -Algorithm SHA256).Hash; dataset_sha256 = (Get-FileHash -LiteralPath (Join-Path $projectRoot 'performance\data\smoke.csv') -Algorithm SHA256).Hash; hostname = $env:COMPUTERNAME; backend_pid = $session.pid; k6 = (& $k6File version); started_at_utc = [DateTime]::UtcNow.ToString('o'); expected_vus = 1; expected_iterations = 5; base_url = 'http://127.0.0.1:3000' }
$arguments = @('run','--quiet','--no-usage-report','--out',('"json=' + (Join-Path $runDir 'raw.ndjson') + '"'),'-e','RUN_AUTHORIZED=1','-e','BASE_URL=http://127.0.0.1:3000','-e',('"OUTPUT_DIR=' + $runDir + '"'),('"' + $scriptFile + '"'))
$testProcess = Start-Process -FilePath $k6File -ArgumentList $arguments -WorkingDirectory $projectRoot -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $runDir 'console.log') -RedirectStandardError (Join-Path $runDir 'stderr.log')
$samplePath = Join-Path $runDir 'monitoring.csv'
while (-not $testProcess.HasExited) {
    foreach ($target in @(@{role='backend';id=$session.pid},@{role='k6';id=$testProcess.Id})) {
        $observed = Get-Process -Id $target.id -ErrorAction SilentlyContinue
        if ($observed) { [pscustomobject]@{ timestamp_utc = [DateTime]::UtcNow.ToString('o'); role = $target.role; pid = $target.id; cpu_seconds_total = $observed.TotalProcessorTime.TotalSeconds; working_set_bytes = $observed.WorkingSet64; private_bytes = $observed.PrivateMemorySize64 } | Export-Csv -LiteralPath $samplePath -Append -NoTypeInformation -Encoding utf8 }
    }
    Start-Sleep -Milliseconds 500
    $testProcess.Refresh()
}
$testProcess.WaitForExit()
$meta.finished_at_utc = [DateTime]::UtcNow.ToString('o')
$meta.exit_code = $testProcess.ExitCode
$meta | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $runDir 'run-metadata.json') -Encoding utf8
$testProcess.ExitCode | Set-Content -LiteralPath (Join-Path $runDir 'exit-code.txt') -Encoding utf8
Write-Output "Smoke finished: exit=$($testProcess.ExitCode); output=$runDir"
# Run result is preserved in exit-code.txt; threshold failure does not erase evidence.
