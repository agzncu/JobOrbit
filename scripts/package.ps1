param([Parameter(Mandatory)][string]$BaseZip, [Parameter(Mandatory)][string]$OutputZip)
$ErrorActionPreference = 'Stop'
& "$PSScriptRoot/build.ps1"
python "$PSScriptRoot/package.py" $BaseZip $OutputZip
if ($LASTEXITCODE) { throw 'Windows packaging failed' }
