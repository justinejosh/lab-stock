# Optional. Leave one completed example in the local demo database.
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath (Split-Path -Parent $PSScriptRoot)
"exec(open('/mnt/labstock/walkthrough.py').read())" | docker compose run --rm -T odoo odoo shell -d labstock --no-http --log-level=warn
if ($LASTEXITCODE) { throw 'The demonstration did not complete.' }
