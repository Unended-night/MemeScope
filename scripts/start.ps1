param()
$ErrorActionPreference = 'Stop'
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$Python = Join-Path $ProjectRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $Python)) {
    throw 'Project .venv not found. Follow the installation steps in README.md.'
}
$FrontendIndex = Join-Path $ProjectRoot 'frontend\dist\index.html'
if (-not (Test-Path -LiteralPath $FrontendIndex)) {
    throw 'Frontend is not built. Run pnpm install and pnpm build in frontend.'
}
Push-Location -LiteralPath $ProjectRoot
try {
    $env:PYTHONUTF8 = '1'
    Write-Host 'MemeScope: http://127.0.0.1:8765 (Ctrl+C to stop)' -ForegroundColor Cyan
    & $Python -m uvicorn backend.main:app --host 127.0.0.1 --port 8765
    exit $LASTEXITCODE
} finally { Pop-Location }
