# Konektron SE — gera o programa de instalação (dist\KonektronSE-Setup-<versão>.exe).
# Uso:  .\scripts\build_installer.ps1            # gera o executável e o instalador
#       .\scripts\build_installer.ps1 -SkipBuild # reaproveita dist\KonektronSE
param([switch]$SkipBuild)
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$env:PYTHONPATH = Join-Path $root "src"  # sempre o código deste repositório, mesmo que a .venv aponte para outra cópia
$python = Join-Path $root ".venv\Scripts\python.exe"

if (-not $SkipBuild) { & (Join-Path $PSScriptRoot "build.ps1") }
if (-not (Test-Path "dist\KonektronSE\KonektronSE.exe")) { throw "Falta dist\KonektronSE. Rode sem -SkipBuild." }

# Inno Setup: usa o instalado; se não houver, baixa a versão portátil (pacote NuGet) para build\tools.
$version = "7.1.1"
$candidates = @(
    "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe",
    "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe",
    (Join-Path $root "build\tools\innosetup\tools\ISCC.exe")
)
$iscc = $candidates | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $iscc) {
    Write-Host "Baixando o Inno Setup $version (portátil)..." -ForegroundColor Cyan
    $folder = Join-Path $root "build\tools\innosetup"
    New-Item -ItemType Directory -Force $folder | Out-Null
    $zip = Join-Path $folder "innosetup.zip"
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
    Invoke-WebRequest "https://www.nuget.org/api/v2/package/Tools.InnoSetup/$version" -OutFile $zip -UseBasicParsing
    Expand-Archive $zip -DestinationPath $folder -Force
    $iscc = Join-Path $folder "tools\ISCC.exe"
}

$appVersion = & $python -c "from konektron.infrastructure.config import APP_VERSION; print(APP_VERSION)"
if ($LASTEXITCODE -ne 0 -or -not $appVersion) { throw "Não foi possível ler a versão do app." }
& $iscc /Qp "/DAppVersion=$appVersion" "installer\konektron.iss"
if ($LASTEXITCODE -ne 0) { throw "Falha no Inno Setup" }
Write-Host "Pronto: dist\KonektronSE-Setup-$appVersion.exe" -ForegroundColor Green
