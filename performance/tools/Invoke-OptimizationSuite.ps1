$ErrorActionPreference='Stop'
$projectRoot=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../..'))
$python=(Get-Content (Join-Path $projectRoot 'performance/config/machine.local.json') -Raw | ConvertFrom-Json).python
$previous='performance/runtime/optimization-smoke-20261130/session.json'
$smoke=Get-Content (Join-Path $projectRoot 'results/optimization-smoke-20261130/summary.json') -Raw | ConvertFrom-Json
if($smoke.metrics.business_correct_rate.values.rate -ne 1){throw 'Smoke correctness gate failed'}
foreach($kind in @('load','stress','spike','soak')) {
  & (Join-Path $PSScriptRoot 'Stop-Sut.ps1') -SessionFile (Join-Path $projectRoot $previous)
  $sessionName='optimized-'+$kind+'-20261130'
  & (Join-Path $PSScriptRoot 'Start-Sut.ps1') -SessionName $sessionName
  $previous='performance/runtime/'+$sessionName+'/session.json'
  $runId='optimized-'+$kind+'-20261130'
  & (Join-Path $PSScriptRoot 'Invoke-OptimizedRun.ps1') -SessionFile (Join-Path $projectRoot $previous) -Kind $kind -RunId $runId
  $dir=Join-Path $projectRoot ('results/'+$runId)
  & $python -B -X utf8 (Join-Path $PSScriptRoot 'phase1_data.py') snapshot --output (Join-Path $dir 'after.sqlite')
  if($LASTEXITCODE -ne 0){throw 'Snapshot failed'}
  $metadata=Get-Content (Join-Path $dir 'run-metadata.json') -Raw | ConvertFrom-Json
  if($metadata.safety_stop){throw ('Safety stop in '+$runId)}
  Write-Output ('COMPLETED '+$runId)
}
