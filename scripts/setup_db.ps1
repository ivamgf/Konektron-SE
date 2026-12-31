# Konektron SE — cria o banco no modo PostgreSQL (opcional).
# Usa a senha do superuser guardada em %APPDATA%\postgresql\pgpass.conf (nunca neste script).
# A senha do usuário da aplicação (konektron_app) é gerada e gravada no .env.
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$envFile = Join-Path $root ".env"
if (-not (Test-Path $envFile)) { Copy-Item (Join-Path $root ".env.example") $envFile }

$psql = (Get-Command psql -ErrorAction SilentlyContinue).Source
if (-not $psql) { $psql = "C:\Program Files\PostgreSQL\18\bin\psql.exe" }
if (-not (Test-Path $psql)) { throw "psql não encontrado. Este computador tem PostgreSQL? Se não, use DB_ENGINE=sqlite." }

& $psql -h localhost -p 5432 -U postgres -d postgres -w -c "select 1;" | Out-Null
if ($LASTEXITCODE -ne 0) {
    Write-Host "Não foi possível conectar como 'postgres' sem senha." -ForegroundColor Red
    Write-Host "Crie o arquivo pgpass.conf (veja o README, seção 'Modo PostgreSQL') e rode de novo."
    exit 1
}

$content = Get-Content $envFile -Raw
$current = [regex]::Match($content, '(?m)^DB_PASSWORD=(.*)$').Groups[1].Value.Trim()
if (-not $current -or $current -eq "troque-esta-senha") {
    $bytes = New-Object byte[] 24
    [Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
    $current = [Convert]::ToBase64String($bytes) -replace '[+/=]', 'x'
    $content = [regex]::Replace($content, '(?m)^DB_PASSWORD=.*$', "DB_PASSWORD=$current")
}
$content = [regex]::Replace($content, '(?m)^DB_ENGINE=.*$', 'DB_ENGINE=postgres')
Set-Content $envFile $content -NoNewline -Encoding utf8

& $psql -h localhost -p 5432 -U postgres -d postgres -w -v ON_ERROR_STOP=1 `
    -v "app_password=$current" -f (Join-Path $PSScriptRoot "setup_db.sql")
if ($LASTEXITCODE -ne 0) { Write-Host "Falha ao criar o banco." -ForegroundColor Red; exit 1 }

$env:PGPASSWORD = $current
& $psql -h localhost -p 5432 -U konektron_app -d konektron_db -c "select current_user, current_database();"
Remove-Item Env:PGPASSWORD
Write-Host "Banco konektron_db pronto. O app cria as tabelas ao iniciar (migrations)." -ForegroundColor Green
Write-Host "Para instalar o driver: .venv\Scripts\python -m pip install -e "".[postgres]"""
