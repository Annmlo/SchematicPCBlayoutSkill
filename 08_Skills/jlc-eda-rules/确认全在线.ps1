param([string]$EdaPath = $env:LCEDA_CLI)
if (!$EdaPath) { $EdaPath = 'lceda-pro' }
$ErrorActionPreference = 'Stop'
$response = & $EdaPath mode query | Out-String
if ($LASTEXITCODE -ne 0) { throw 'STOP: EDA mode query failed' }
$result = $response | ConvertFrom-Json
if ($result.ok -isnot [bool] -or !$result.ok -or
    $result.value.mode -isnot [string] -or $result.value.mode -cne 'ONLINE') {
    throw 'STOP: full ONLINE mode required before opening or writing'
}
$result.value.mode
