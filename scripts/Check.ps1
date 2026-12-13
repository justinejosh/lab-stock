# Verify the running service and the installed native applications.
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath (Split-Path -Parent $PSScriptRoot)
$settings = Get-Content -LiteralPath '.env' -Raw | ConvertFrom-StringData
$url = "http://127.0.0.1:$($settings.LABSTOCK_PORT)"
$login = Invoke-WebRequest -UseBasicParsing -Uri "$url/web/login" -TimeoutSec 120
if ($login.Content -notmatch 'name="login"') { throw 'Odoo login form unavailable.' }
$body = @{
    jsonrpc = '2.0'
    method = 'call'
    id = 1
    params = @{ db = 'labstock'; login = 'admin'; password = $settings.ODOO_ADMIN_PASSWORD }
} | ConvertTo-Json
$session = Invoke-RestMethod -Uri "$url/web/session/authenticate" -Method Post -ContentType 'application/json' -Body $body
if (-not $session.result.uid) { throw 'Local admin authentication failed.' }
Write-Host "Odoo session verified at $url"
$modules = docker compose exec -T db psql -U labstock -d labstock -Atc "SELECT name FROM ir_module_module WHERE state='installed'"
if ($LASTEXITCODE) { throw 'Could not query module status.' }
foreach ($name in 'contacts','stock','purchase','purchase_stock','sale_management','sale_stock','lab_supply_management') {
    if ($modules -notcontains $name) { throw "Missing module $name" }
    Write-Host "$name installed"
}
