param([Parameter(Mandatory)][string]$SessionFile,[Parameter(Mandatory)][ValidateSet('load','stress','spike','soak')][string]$Kind,[Parameter(Mandatory)][string]$RunId)
$SoakRate=20
$seconds=@{load=660;stress=690;spike=400;soak=900}[$Kind]
$pre=if($Kind -eq 'load'){64}else{256}
$max=if($Kind -eq 'load'){128}else{256}
$nominal=@{load=3030;stress=11625;spike=4200;soak=15855}[$Kind]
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
$env:K6_WEB_DASHBOARD='true'
$env:K6_WEB_DASHBOARD_PORT='-1'
$env:K6_WEB_DASHBOARD_OPEN='false'
$env:K6_WEB_DASHBOARD_PERIOD=if($Kind -eq 'spike'){'1s'}else{'5s'}
$env:K6_WEB_DASHBOARD_EXPORT=Join-Path $runDir 'k6-dashboard.html'
$env:K6_WEB_DASHBOARD_RECORD=Join-Path $runDir 'dashboard-events.ndjson.gz'
$k6File = (Get-Command k6.exe).Source
$scenarioName=(Get-Culture).TextInfo.ToTitleCase($Kind)
$runDate=Get-Date -Format 'yyyyMMdd'
$wrapper=Join-Path $projectRoot ('performance/scripts/23120355_'+$scenarioName+'_'+$runDate+'.js')
if(-not (Test-Path $wrapper)){
  & ((Get-Content (Join-Path $projectRoot 'performance/config/machine.local.json') -Raw | ConvertFrom-Json).python) -X utf8 (Join-Path $PSScriptRoot 'name_test_plans.py') --student-id 23120355 --date $runDate --scenario $scenarioName
  if($LASTEXITCODE -ne 0){throw 'Wrapper creation failed'}
}
$scriptFile = Join-Path $projectRoot ('performance\scripts\23120355_'+$scenarioName+'_'+$runDate+'.js')
& $k6File inspect -e ('SOAK_RATE='+$SoakRate) $scriptFile | Set-Content -LiteralPath (Join-Path $runDir 'effective-options.json') -Encoding utf8
if ($LASTEXITCODE -ne 0) { throw 'Inspect failed.' }
$metadata = [ordered]@{ run_id=$RunId; type=('optimized-eshop-'+$Kind); hostname=$env:COMPUTERNAME; started_at_utc=[DateTime]::UtcNow.ToString('o'); backend_pid=$session.pid; sut_revision=((Get-Content (Join-Path $projectRoot 'performance/config/environment.json') -Raw | ConvertFrom-Json).sut_revision); script_revision=(git -C $projectRoot rev-parse HEAD); script=(Join-Path $projectRoot ('performance\scripts\23120355_'+$scenarioName+'_'+$runDate+'.js')); planned_seconds=$seconds; graceful_stop_seconds=30; preallocated_vus=$pre; max_vus=$max; target_workflows=$nominal; soak_rate=$SoakRate; base_url='http://127.0.0.1:3002'; safety_stop=$null }
$hashes = @{}
foreach ($relative in @('performance/config/profiles.js','performance/workflows/new-customer.js','performance/workflows/new-customer-core.js','performance/workflows/csv.js',('performance/data/'+$Kind+'.csv'),('performance/scripts/23120355_'+$scenarioName+'_'+$runDate+'.js'),('performance/scripts/'+$Kind+'.js'))) { $hashes[$relative]=(Get-FileHash -LiteralPath (Join-Path $projectRoot $relative) -Algorithm SHA256).Hash }
$metadata.input_sha256=$hashes
$metadata | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath (Join-Path $runDir 'run-metadata.json') -Encoding utf8
$arguments=@('run','--no-usage-report','--out',('"json=' + (Join-Path $runDir 'raw.ndjson') + '"'),'-e','RUN_AUTHORIZED=1','-e','BASE_RATE=5','-e',('SOAK_RATE='+$SoakRate),'-e','BASE_URL=http://127.0.0.1:3002','-e',('"OUTPUT_DIR=' + $runDir + '"'),('"'+$scriptFile+'"'))
$testProcess=Start-Process -FilePath $k6File -ArgumentList $arguments -WorkingDirectory $projectRoot -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $runDir 'console.log') -RedirectStandardError (Join-Path $runDir 'stderr.log')
# Retain the Windows process handle so ExitCode remains available after exit.
$retainedTestHandle=$testProcess.Handle
$guardProcess=Start-Process -FilePath ((Get-Content (Join-Path $projectRoot 'performance/config/machine.local.json') -Raw | ConvertFrom-Json).python) -ArgumentList @('-B','-X','utf8',(Join-Path $PSScriptRoot 'http_safety_guard.py'),$runDir,'950') -WindowStyle Hidden -PassThru -RedirectStandardError (Join-Path $runDir 'guard-stderr.log')
Write-Host "k6 PID=$($testProcess.Id); backend PID=$($session.pid); demo port=3002; output=$runDir"
$clock=[Diagnostics.Stopwatch]::StartNew(); $lowMemorySince=$null; $largeProcessSince=@{}; $poll=0; $freeBytes=$null
while (-not $testProcess.HasExited) {
    if (Test-Path (Join-Path $runDir 'http-safety-stop.json')) { $metadata.safety_stop='http_failure_above_50pct_for_30s' }
    $poll++
    if($poll % 5 -eq 1){ Write-Host ("k6 {0}: elapsed {1:N0}s / {2}s; backend PID {3}; k6 PID {4}" -f $Kind,$clock.Elapsed.TotalSeconds,$seconds,$session.pid,$testProcess.Id) }
    if ($poll % 5 -eq 1) {
        $freeBytes=[long](Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory*1KB
        if ($freeBytes -lt 768MB) { if ($null -eq $lowMemorySince) { $lowMemorySince=$clock.Elapsed.TotalSeconds } }
        else { $lowMemorySince=$null }
    }
    foreach ($target in @(@{role='backend';id=$session.pid},@{role='k6';id=$testProcess.Id})) {
        $observed=Get-Process -Id $target.id -ErrorAction SilentlyContinue
        if ($observed) {
            [pscustomobject]@{ timestamp_utc=[DateTime]::UtcNow.ToString('o'); elapsed_seconds=$clock.Elapsed.TotalSeconds; role=$target.role; pid=$target.id; cpu_seconds_total=$observed.TotalProcessorTime.TotalSeconds; working_set_bytes=$observed.WorkingSet64; private_bytes=$observed.PrivateMemorySize64; available_ram_bytes=$freeBytes; wal_size_bytes=$(if(Test-Path (Join-Path $projectRoot 'eshop-sut/backend/database.sqlite-wal')){(Get-Item (Join-Path $projectRoot 'eshop-sut/backend/database.sqlite-wal')).Length}else{0}); shm_size_bytes=$(if(Test-Path (Join-Path $projectRoot 'eshop-sut/backend/database.sqlite-shm')){(Get-Item (Join-Path $projectRoot 'eshop-sut/backend/database.sqlite-shm')).Length}else{0}); database_size_bytes=(Get-Item (Join-Path $projectRoot 'eshop-sut/backend/database.sqlite')).Length } | Export-Csv -LiteralPath (Join-Path $runDir 'monitoring.csv') -Append -NoTypeInformation -Encoding utf8
            if ($observed.PrivateMemorySize64 -gt 1536MB) { if (-not $largeProcessSince.ContainsKey($target.role)) { $largeProcessSince[$target.role]=$clock.Elapsed.TotalSeconds } }
            else { $largeProcessSince.Remove($target.role) }
        } elseif ($target.role -eq 'backend') { $metadata.safety_stop='backend_exited' }
    }
    if ($null -ne $lowMemorySince -and $clock.Elapsed.TotalSeconds-$lowMemorySince -ge 15) { $metadata.safety_stop='available_ram_below_768MiB_for_15s' }
    foreach ($key in @($largeProcessSince.Keys)) { if ($clock.Elapsed.TotalSeconds-$largeProcessSince[$key] -ge 30) { $metadata.safety_stop="${key}_private_bytes_above_1.5GiB_for_30s" } }
    if ($clock.Elapsed.TotalSeconds -gt ($seconds+45)) { $metadata.safety_stop='run_deadline_exceeded' }
    if ($metadata.safety_stop) { Stop-Process -Id $testProcess.Id -ErrorAction SilentlyContinue; break }
    Start-Sleep -Seconds 1
    $testProcess.Refresh()
}
$testProcess.WaitForExit()
New-Item -ItemType File -Path (Join-Path $runDir 'guard-stop.signal') | Out-Null
$guardProcess.WaitForExit(5000) | Out-Null
$metadata.finished_at_utc=[DateTime]::UtcNow.ToString('o');$metadata.exit_code=$testProcess.ExitCode
$metadata | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath (Join-Path $runDir 'run-metadata.json') -Encoding utf8
$testProcess.ExitCode | Set-Content -LiteralPath (Join-Path $runDir 'exit-code.txt') -Encoding utf8
Write-Output "$Kind finished: exit=$($testProcess.ExitCode); safety_stop=$($metadata.safety_stop); output=$runDir"
