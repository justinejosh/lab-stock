$ErrorActionPreference = 'Stop'
. "$PSScriptRoot/Initialize.ps1"

function Invoke-LabStockCompose {
    docker compose @args
    if ($LASTEXITCODE) { throw "Compose failed with exit code $LASTEXITCODE." }
}

Invoke-LabStockCompose up -d --wait db
Invoke-LabStockCompose stop odoo
Invoke-LabStockCompose run --rm -T odoo odoo -d labstock -i 'contacts,purchase_stock,sale_management,sale_stock,lab_supply_management' -u lab_supply_management --stop-after-init --no-http --max-cron-threads=0
$env:DEMO_PASSWORD = $local.DEMO_PASSWORD
$env:ODOO_ADMIN_PASSWORD = $local.ODOO_ADMIN_PASSWORD
$env:LABSTOCK_URL = "http://127.0.0.1:$($local.LABSTOCK_PORT)"
try {
    "exec(open('/mnt/labstock/provision.py').read())" | docker compose run --rm -T -e DEMO_PASSWORD -e ODOO_ADMIN_PASSWORD -e LABSTOCK_URL odoo odoo shell -d labstock --no-http
    if ($LASTEXITCODE) { throw 'Administrator setup failed.' }
} finally {
    $env:ODOO_ADMIN_PASSWORD = $null
    $env:DEMO_PASSWORD = $null
}
Invoke-LabStockCompose up -d --wait odoo
Write-Host "LabStock is ready at $env:LABSTOCK_URL"
