# Konektron SE — gera o executável para Windows com o PyInstaller.
# Resultado: dist\KonektronSE\KonektronSE.exe (pasta portátil; o usuário final não instala nada).
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$env:PYTHONPATH = Join-Path $root "src"  # sempre o código deste repositório, mesmo que a .venv aponte para outra cópia
$python = Join-Path $root ".venv\Scripts\python.exe"
if (-not (Test-Path $python)) { throw "Rode antes: .\scripts\run.ps1 -Test" }

$pkg = "src\konektron"
& $python -m PyInstaller --noconfirm --clean --windowed `
    --name KonektronSE `
    --icon "$pkg\assets\konektron.ico" `
    --paths src `
    --collect-submodules konektron `
    --hidden-import sqlalchemy.dialects.sqlite `
    --add-data "$pkg\assets;konektron\assets" `
    --hidden-import PySide6.QtSvg `
    --add-data "$pkg\ui\theme\app.qss;konektron\ui\theme" `
    --add-data "$pkg\infrastructure\migrations;konektron\infrastructure\migrations" `
    "$pkg\__main__.py"
if ($LASTEXITCODE -ne 0) { throw "Falha no PyInstaller" }

Copy-Item ".env.example" "dist\KonektronSE\.env" -Force
Write-Host "Pronto: dist\KonektronSE\KonektronSE.exe" -ForegroundColor Green
