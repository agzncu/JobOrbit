$ErrorActionPreference = 'Stop'
Push-Location (Split-Path $PSScriptRoot -Parent)
try {
    npm.cmd --prefix frontend/resume run build
    if ($LASTEXITCODE) { throw 'Resume UI build failed' }
    npm.cmd --prefix desktop run build
    if ($LASTEXITCODE) { throw 'Desktop build failed' }
    foreach ($item in (Get-ChildItem -LiteralPath frontend/workbench -Filter '*.js' -File)) {
        node --check $item.FullName
        if ($LASTEXITCODE) { throw "Syntax error in $item" }
    }
} finally { Pop-Location }
