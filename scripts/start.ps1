param([ValidateRange(1024,65535)][int]$Port = 18010)
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
if (!(Test-Path "$root/frontend/workbench/resume-studio/index.html")) { & "$PSScriptRoot/build.ps1" }
Push-Location "$root/backend"
try {
    & ../.venv/Scripts/python.exe -B -m scripts.preview --port $Port
    if ($LASTEXITCODE) { throw 'Preview stopped with an error' }
} finally { Pop-Location }
