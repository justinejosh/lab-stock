"""Synthetic training records. Also callable by a trusted local Odoo shell."""
from datetime import timedelta

from odoo import Command, api, fields, models
from odoo.exceptions import AccessError

PREFIX = "lab_supply_management."

# Code, supply, category, opening units, minimum, target, unit cost
CATALOG = [
    ("TUBE", "Test tubes, rack of 50", "Labware", 12, 5, 20, 16),
    ("SLIDE", "Microscope slides, box of 72", "Labware", 3, 6, 18, 9),
    ("PIP", "Transfer pipettes, pack of 100", "Labware", 18, 8, 24, 12),
    ("GLOVE", "Nitrile gloves M, box of 100", "Protection", 4, 10, 30, 8),
    ("CUP", "Specimen containers, pack of 25", "Labware", 14, 5, 20, 11),
    ("REAG", "Laboratory reagent, training pack", "Reagents", 7, 3, 12, 24),
    ("SYR", "Disposable syringes, box of 50", "Labware", 6, 4, 16, 19),
    ("GOG", "Protective goggles", "Protection", 10, 4, 12, 14),
]


class LabSupplyDemo(models.Model):
    _inherit = "lab.supply.request"

    @api.model
    def _seed_demo(self):
        if not self.env.su:
            raise AccessError("Demo provisioning requires the local administrator shell.")
        env = self.env

        def ensure(key, model, values):
            xmlid = PREFIX + "demo_" + key
            record = env.ref(xmlid, raise_if_not_found=False)
            if record:
                return record, False
            record = env[model].with_context(no_reset_password=True, tracking_disable=True).create(values)
            env["ir.model.data"]._update_xmlids([{
                "xml_id": xmlid, "record": record, "noupdate": True,
            }])
            return record, True

        def user(key, name, group):
            return ensure(key, "res.users", {
                "name": name, "login": "lab." + key, "email": key + "@labstock.example",
                "group_ids": [Command.set([env.ref(group).id])],
                "company_id": env.company.id, "company_ids": [Command.set(env.company.ids)],
            })[0]

        warehouse = env["stock.warehouse"].search([("company_id", "=", env.company.id)], limit=1)
        if env.ref("stock.group_stock_multi_locations") not in env.ref("base.group_user").implied_ids:
            env["res.config.settings"].create({"group_stock_multi_locations": True}).execute()
        staff = user("staff", "Mira Santos", PREFIX + "group_staff")
        manager = user("manager", "Dante Flores", PREFIX + "group_manager")
        buyer = user("buyer", "Elena Cruz", PREFIX + "group_procurement")
        user("stock", "Noel Tan", "stock.group_stock_user")
        departments = {}
        for key, name in (("chemistry", "Clinical Chemistry"), ("microscopy", "Microscopy")):
            departments[key] = ensure(key, "lab.department", {"name": name, "manager_id": manager.id})[0]
            ensure("location_" + key, "stock.location", {
                "name": name, "usage": "internal", "location_id": warehouse.view_location_id.id,
                "company_id": env.company.id,
            })

        vendors = [
            ensure(key, "res.partner", {
                "name": name, "is_company": True, "supplier_rank": 1,
                "email": "orders@" + key + ".example",
            })[0]
            for key, name in (("meridian", "Meridian Lab Supplies"), ("cove", "Cove Scientific"))
        ]
        products = {}
        for code, name, category, initial, minimum, maximum, price in CATALOG:
            category_rec = ensure("category_" + category.lower(), "product.category", {
                "name": "Laboratory / " + category,
            })[0]
            product, created = ensure(code, "product.product", {
                "name": name, "default_code": "LAB-" + code, "categ_id": category_rec.id,
                "type": "consu", "is_storable": True, "purchase_ok": True, "sale_ok": True,
                "standard_price": price, "list_price": price * 1.25,
            })
            products[code] = product
            for index, vendor in enumerate(vendors):
                ensure("price_%s_%s" % (code, index), "product.supplierinfo", {
                    "partner_id": vendor.id, "product_tmpl_id": product.product_tmpl_id.id,
                    "price": price + index, "delay": 3 - index, "min_qty": 1,
                })
            if created:
                quant = env["stock.quant"].with_context(inventory_mode=True).create({
                    "product_id": product.id, "location_id": warehouse.lot_stock_id.id,
                    "inventory_quantity": initial,
                })
                quant.action_apply_inventory()
            ensure("reorder_" + code, "stock.warehouse.orderpoint", {
                "product_id": product.id, "location_id": warehouse.lot_stock_id.id,
                "product_min_qty": minimum, "product_max_qty": maximum, "trigger": "manual",
            })

        scenarios = [
            ("draft", "chemistry", "Replace worn eye protection for new staff.", [("GOG", 2)]),
            ("submitted", "microscopy", "Restock the slide cabinet for next week.", [("SLIDE", 12), ("GLOVE", 8)]),
            ("approved", "chemistry", "Replenish routine bench supplies.", [("TUBE", 6), ("PIP", 4)]),
            ("rejected", "chemistry", "Request reserve packs for training.", [("REAG", 5)]),
            ("linked", "microscopy", "Replace consumables issued to the teaching lab.", [("CUP", 6)]),
        ]
        for state, department, note, items in scenarios:
            key = PREFIX + "demo_request_" + state
            if env.ref(key, raise_if_not_found=False):
                continue
            request = self.with_user(staff).create({
                "department_id": departments[department].id, "justification": note,
                "required_date": fields.Date.today() + timedelta(days=7),
                "priority": "1" if state == "submitted" else "0",
                "line_ids": [Command.create({"product_id": products[code].id, "quantity": qty})
                             for code, qty in items],
            })
            if state != "draft":
                request.action_submit()
            if state == "rejected":
                request.with_user(manager).action_reject("Use the existing training stock first.")
            if state in ("approved", "linked"):
                request.with_user(manager).action_approve()
            if state == "linked":
                request.with_user(buyer).action_generate_rfq(vendors[0].id)
            env["ir.model.data"]._update_xmlids([{"xml_id": key, "record": request, "noupdate": True}])

        if "sale.order" in env:
            customer = ensure("customer", "res.partner", {
                "name": "North Quay Training Centre", "is_company": True, "customer_rank": 1,
            })[0]
            ensure("quotation", "sale.order", {
                "partner_id": customer.id,
                "order_line": [Command.create({"product_id": products["GOG"].id, "product_uom_qty": 2})],
            })
