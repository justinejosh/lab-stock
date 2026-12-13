"""Run from the local Odoo shell before making the HTTP service available."""
import os

if env.company.name == "My Company":
    env.company.name = "LabStock Training Laboratory"
warehouse = env["stock.warehouse"].search([
    ("company_id", "=", env.company.id), ("code", "=", "WH"), ("name", "=", "My Company"),
], limit=1)
if warehouse:
    warehouse.name = "LabStock Central"
env["lab.supply.request"]._seed_demo()
for role in ("staff", "manager", "buyer", "stock"):
    env.ref("lab_supply_management.demo_" + role).write({"password": os.environ["DEMO_PASSWORD"]})
admin = env.ref("base.user_admin")
admin.write({"password": os.environ["ODOO_ADMIN_PASSWORD"]})
env["ir.config_parameter"].set_param("web.base.url", os.environ["LABSTOCK_URL"])
env.cr.commit()
print("LabStock administrator configured.")
