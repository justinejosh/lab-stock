$ErrorActionPreference = 'Stop'
. "$PSScriptRoot/Initialize.ps1"
docker compose up -d --wait db
if ($LASTEXITCODE) { throw 'Database not ready.' }
New-Item -ItemType Directory -Force -Path '.local' | Out-Null
$log = '.local/tests.log'
# Keep stderr (Odoo's log stream) and stdout together on Windows PowerShell.
$ErrorActionPreference = 'Continue'
docker compose run --rm -T odoo odoo -d labstock_test --db-filter='^labstock_test$' `
    -i 'sale_management,sale_stock,lab_supply_management' -u lab_supply_management `
    --test-tags /lab_supply_management --stop-after-init --max-cron-threads=0 *> $log
$code = $LASTEXITCODE
$ErrorActionPreference = 'Stop'
$summary = Select-String -LiteralPath $log -Pattern 'odoo.tests.result:' | Select-Object -Last 1
if ($summary) { Write-Host $summary.Line }
if ($code -ne 0 -or -not (Select-String -LiteralPath $log -Quiet -Pattern '0 failed, 0 error\(s\) of [1-9][0-9]* tests')) {
    Get-Content -LiteralPath $log -Tail 30
    throw "Odoo tests did not pass. See $log"
}
