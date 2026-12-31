# Konektron SE — prepara o ambiente (na primeira vez) e abre o aplicativo.
# Uso:  .\scripts\run.ps1            (abre o app)
#       .\scripts\run.ps1 -Test      (roda os testes)
#       .\scripts\run.ps1 arquivo.drawio
param(
    [switch]$Test,
    [Parameter(ValueFromRemainingArguments = $true)][string[]]$Files
)
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

$python = Join-Path $root ".venv\Scripts\python.exe"
if (-not (Test-Path $python)) {
    Write-Host "Criando ambiente virtual (.venv)..." -ForegroundColor Cyan
    python -m venv .venv
    $ErrorActionPreference = "Continue"   # avisos do pip vão para stderr
    & $python -m pip install --upgrade pip 2>&1 | ForEach-Object { "$_" }
    & $python -m pip install -e ".[dev]" 2>&1 | ForEach-Object { "$_" }
    if ($LASTEXITCODE -ne 0) { Write-Host "Falha ao instalar as dependências." -ForegroundColor Red; exit 1 }
    $ErrorActionPreference = "Stop"
}
if (-not (Test-Path (Join-Path $root ".env"))) {
    Copy-Item (Join-Path $root ".env.example") (Join-Path $root ".env")
    Write-Host "Arquivo .env criado (modo SQLite)." -ForegroundColor Cyan
}

# Daqui em diante, mensagens do Python em stderr não interrompem o script
# (o PowerShell ISE trata qualquer texto em stderr como erro).
$ErrorActionPreference = "Continue"
if ($Test) {
    & $python -m pytest -q 2>&1 | ForEach-Object { "$_" }
    exit $LASTEXITCODE
}
Write-Host "Abrindo o Konektron SE... (feche a janela do app para voltar ao PowerShell)" -ForegroundColor Cyan
$env:PYTHONPATH = Join-Path (Split-Path -Parent $PSScriptRoot) "src"  # sempre o código deste repositório
& $python -m konektron @Files 2>&1 | ForEach-Object { "$_" }
if ($LASTEXITCODE -ne 0) {
    Write-Host "O Konektron SE fechou com erro (código $LASTEXITCODE). Log: $env:LOCALAPPDATA\KonektronSE\Logs\konektron.log" -ForegroundColor Red
}
