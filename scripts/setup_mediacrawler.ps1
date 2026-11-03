param(
    [string]$UvPath = 'uv',
    [string]$GitPath = 'git',
    [string]$PythonPath = '3.12'
)
$ErrorActionPreference = 'Stop'
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$External = Join-Path $ProjectRoot 'external'
$Repo = Join-Path $External 'MediaCrawler'
New-Item -ItemType Directory -Force -Path $External | Out-Null
if (-not (Test-Path -LiteralPath (Join-Path $Repo 'main.py'))) {
    & $GitPath clone --depth 1 https://github.com/NanmiCoder/MediaCrawler.git $Repo
    if ($LASTEXITCODE -ne 0) { throw 'Official repository download failed. Check your network; no existing files were replaced.' }
}
Write-Host 'NON-COMMERCIAL LEARNING LICENSE 1.1: learning/research only; no large-scale or commercial crawling.'
& $UvPath sync --project $Repo --python $PythonPath --index-url https://pypi.org/simple --no-dev
if ($LASTEXITCODE -ne 0) { throw 'MediaCrawler dependency install failed. Crawling is NOT marked ready.' }
$Python = Join-Path $Repo '.venv\Scripts\python.exe'
$env:PYTHONUTF8 = '1'
Push-Location -LiteralPath $Repo
try {
    & $Python main.py --help
    if ($LASTEXITCODE -ne 0) { throw 'Upstream CLI verification failed. Crawling is NOT marked ready.' }
} finally { Pop-Location }
$Marker = Join-Path $ProjectRoot 'data\mediacrawler_ready.json'
$ReadyInfo = @{ checked_at = (Get-Date).ToString('o'); repository = 'https://github.com/NanmiCoder/MediaCrawler'; cli_checked = $true }
$ReadyInfo | ConvertTo-Json | Set-Content -LiteralPath $Marker -Encoding utf8
Write-Host 'Dependencies and CLI verified. Complete normal platform login in the separate Chrome/Edge window.' -ForegroundColor Green
