$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath (Split-Path -Parent $PSScriptRoot)

function New-LabStockSecret {
    $bytes = New-Object byte[] 24
    $rng = [Security.Cryptography.RandomNumberGenerator]::Create()
    try { $rng.GetBytes($bytes) } finally { $rng.Dispose() }
    return ([BitConverter]::ToString($bytes)).Replace('-', '').ToLowerInvariant()
}

if (-not (Test-Path -LiteralPath '.env')) {
    $settings = Get-Content -LiteralPath '.env.example' | ForEach-Object {
        if ($_ -match '^[A-Z_]+=$') { $_ + (New-LabStockSecret) } else { $_ }
    }
    Set-Content -LiteralPath '.env' -Value $settings -Encoding Ascii
}
$local = Get-Content -LiteralPath '.env' -Raw | ConvertFrom-StringData
foreach ($key in 'POSTGRES_PASSWORD','APP_DB_PASSWORD','MASTER_PASSWORD','ODOO_ADMIN_PASSWORD','DEMO_PASSWORD') {
    if ($local[$key] -notmatch '^[a-zA-Z0-9]{24,}$') { throw "Missing or invalid $key in .env. Use 24 or more letters and digits." }
}
$config = (Get-Content -LiteralPath 'config/odoo.conf.template' -Raw).Replace('@MASTER_PASSWORD@', $local.MASTER_PASSWORD)
Set-Content -LiteralPath 'config/odoo.conf' -Value $config -Encoding Ascii
docker compose config --quiet
if ($LASTEXITCODE) { throw 'Compose validation failed.' }
