$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
Push-Location $root
try {
    if (!(Test-Path .venv/Scripts/python.exe)) {
        python -m venv .venv
        if ($LASTEXITCODE) { throw 'Virtual environment setup failed' }
    }
    & ./.venv/Scripts/python.exe -m pip install -r requirements.txt
    if ($LASTEXITCODE) { throw 'Backend setup failed' }
    foreach ($app in @('desktop', 'frontend/resume')) {
        npm.cmd --prefix $app ci --ignore-scripts --no-audit --no-fund
        if ($LASTEXITCODE) { throw "npm ci failed for $app" }
    }
    & ./scripts/build.ps1
} finally { Pop-Location }
