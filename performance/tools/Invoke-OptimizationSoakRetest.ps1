$ErrorActionPreference='Stop'
$projectRoot=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../..'))
$python=(Get-Content (Join-Path $projectRoot 'performance/config/machine.local.json') -Raw | ConvertFrom-Json).python
$deadline=(Get-Date).AddMinutes(10)
while(-not (Test-Path (Join-Path $projectRoot 'results/optimized-soak-20261130/after.json'))) {
  if((Get-Date) -gt $deadline){throw 'Original Soak has not finished; no backend was stopped'}
  Start-Sleep -Seconds 1
}
& (Join-Path $PSScriptRoot 'Stop-Sut.ps1') -SessionFile (Join-Path $projectRoot 'performance/runtime/optimized-soak-20261130/session.json')
& (Join-Path $PSScriptRoot 'Start-Sut.ps1') -SessionName optimized-soak-retest-20261130
& (Join-Path $PSScriptRoot 'Invoke-OptimizedRun.ps1') -SessionFile (Join-Path $projectRoot 'performance/runtime/optimized-soak-retest-20261130/session.json') -Kind soak -RunId optimized-soak-retest-20261130
& $python -B -X utf8 (Join-Path $PSScriptRoot 'phase1_data.py') snapshot --output (Join-Path $projectRoot 'results/optimized-soak-retest-20261130/after.sqlite')
if($LASTEXITCODE -ne 0){throw 'Retest snapshot failed'}
