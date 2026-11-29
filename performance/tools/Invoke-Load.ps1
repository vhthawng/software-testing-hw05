param([Parameter(Mandatory)][string]$SessionFile, [string]$RunId = ('load-' + (Get-Date -Format 'yyyyMMdd-HHmmss')))
$ErrorActionPreference = 'Stop'
$projectRoot = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\..'))
if ($RunId -notmatch '^[a-zA-Z0-9_-]+$') { throw 'Invalid run ID.' }
$session = Get-Content -LiteralPath $SessionFile -Raw | ConvertFrom-Json
$backend = Get-Process -Id $session.pid -ErrorAction Stop
if ($backend.StartTime.ToUniversalTime().Ticks -ne ([DateTime]$session.started_at_utc).ToUniversalTime().Ticks) { throw 'Backend PID changed.' }
$runDir = Join-Path $projectRoot "results\$RunId"
if (Test-Path -LiteralPath $runDir) { throw 'Run directory exists.' }
New-Item -ItemType Directory -Path $runDir | Out-Null
$selection = Get-Content -LiteralPath (Join-Path $projectRoot 'performance\config\calibration-result.json') -Raw | ConvertFrom-Json
if ($selection.base_rate_workflows_per_second -ne 5) { throw 'Recompute Load profile/metadata for selected rate before running.' }
$k6File = (Get-Command k6.exe).Source
$scriptFile = Join-Path $projectRoot 'performance\scripts\load.js'
& $k6File inspect $scriptFile | Set-Content -LiteralPath (Join-Path $runDir 'effective-options.json') -Encoding utf8
if ($LASTEXITCODE -ne 0) { throw 'Inspect failed.' }
$metadata = [ordered]@{ run_id=$RunId; type='real-eshop-load'; hostname=$env:COMPUTERNAME; started_at_utc=[DateTime]::UtcNow.ToString('o'); backend_pid=$session.pid; sut_revision=(git -C (Join-Path $projectRoot 'eshop-sut') rev-parse HEAD); script_revision=(git -C $projectRoot rev-parse HEAD); script=(Join-Path $projectRoot 'performance\scripts\load.js'); planned_seconds=660; graceful_stop_seconds=30; preallocated_vus=64; max_vus=128; target_workflows=3030; base_url='http://127.0.0.1:3000'; safety_stop=$null }
$hashes = @{}
foreach ($relative in @('performance/config/profiles.js','performance/workflows/new-customer.js','performance/workflows/new-customer-core.js','performance/workflows/csv.js','performance/data/load.csv')) { $hashes[$relative]=(Get-FileHash -LiteralPath (Join-Path $projectRoot $relative) -Algorithm SHA256).Hash }
$metadata.input_sha256=$hashes
$metadata | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath (Join-Path $runDir 'run-metadata.json') -Encoding utf8
$arguments=@('run','--quiet','--no-usage-report','--out',('"json=' + (Join-Path $runDir 'raw.ndjson') + '"'),'-e','RUN_AUTHORIZED=1','-e','BASE_RATE=5','-e','BASE_URL=http://127.0.0.1:3000','-e',('"OUTPUT_DIR=' + $runDir + '"'),('"'+$scriptFile+'"'))
$testProcess=Start-Process -FilePath $k6File -ArgumentList $arguments -WorkingDirectory $projectRoot -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $runDir 'console.log') -RedirectStandardError (Join-Path $runDir 'stderr.log')
$clock=[Diagnostics.Stopwatch]::StartNew(); $lowMemorySince=$null; $largeProcessSince=@{}; $poll=0; $freeBytes=$null
while (-not $testProcess.HasExited) {
    $poll++
    if ($poll % 5 -eq 1) {
        $freeBytes=[long](Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory*1KB
        if ($freeBytes -lt 768MB) { if ($null -eq $lowMemorySince) { $lowMemorySince=$clock.Elapsed.TotalSeconds } }
        else { $lowMemorySince=$null }
    }
    foreach ($target in @(@{role='backend';id=$session.pid},@{role='k6';id=$testProcess.Id})) {
        $observed=Get-Process -Id $target.id -ErrorAction SilentlyContinue
        if ($observed) {
            [pscustomobject]@{ timestamp_utc=[DateTime]::UtcNow.ToString('o'); elapsed_seconds=$clock.Elapsed.TotalSeconds; role=$target.role; pid=$target.id; cpu_seconds_total=$observed.TotalProcessorTime.TotalSeconds; working_set_bytes=$observed.WorkingSet64; private_bytes=$observed.PrivateMemorySize64; available_ram_bytes=$freeBytes } | Export-Csv -LiteralPath (Join-Path $runDir 'monitoring.csv') -Append -NoTypeInformation -Encoding utf8
            if ($observed.PrivateMemorySize64 -gt 1536MB) { if (-not $largeProcessSince.ContainsKey($target.role)) { $largeProcessSince[$target.role]=$clock.Elapsed.TotalSeconds } }
            else { $largeProcessSince.Remove($target.role) }
        } elseif ($target.role -eq 'backend') { $metadata.safety_stop='backend_exited' }
    }
    if ($null -ne $lowMemorySince -and $clock.Elapsed.TotalSeconds-$lowMemorySince -ge 15) { $metadata.safety_stop='available_ram_below_768MiB_for_15s' }
    foreach ($key in @($largeProcessSince.Keys)) { if ($clock.Elapsed.TotalSeconds-$largeProcessSince[$key] -ge 30) { $metadata.safety_stop="${key}_private_bytes_above_1.5GiB_for_30s" } }
    if ($clock.Elapsed.TotalSeconds -gt 705) { $metadata.safety_stop='run_deadline_exceeded' }
    if ($metadata.safety_stop) { Stop-Process -Id $testProcess.Id -ErrorAction SilentlyContinue; break }
    Start-Sleep -Seconds 1
    $testProcess.Refresh()
}
$testProcess.WaitForExit()
$metadata.finished_at_utc=[DateTime]::UtcNow.ToString('o');$metadata.exit_code=$testProcess.ExitCode
$metadata | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath (Join-Path $runDir 'run-metadata.json') -Encoding utf8
$testProcess.ExitCode | Set-Content -LiteralPath (Join-Path $runDir 'exit-code.txt') -Encoding utf8
Write-Output "Load finished: exit=$($testProcess.ExitCode); safety_stop=$($metadata.safety_stop); output=$runDir"
