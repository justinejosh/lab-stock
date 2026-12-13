"""Leave one traceable purchasing and stock example in the local training database."""
from datetime import timedelta

from odoo import Command, fields


def demo(key):
    return env.ref("lab_supply_management.demo_" + key)


def receive(picking, quantity):
    picking = picking.with_user(demo("stock"))
    picking.move_ids.quantity = quantity
    picking.move_ids.picked = True
    action = picking.button_validate()
    if isinstance(action, dict) and action.get("res_model") == "stock.backorder.confirmation":
        wizard = env["stock.backorder.confirmation"].with_user(demo("stock")).with_context(
            **action["context"]
        ).create({})
        wizard.process()
    if picking.state != "done":
        raise RuntimeError("Validation did not complete for %s" % picking.name)


def available(location):
    return env["stock.quant"]._get_available_quantity(product, location, strict=True)


if env.cr.dbname != "labstock":
    raise RuntimeError("This walkthrough is for the local labstock training database only.")

product = demo("TUBE")
warehouse = env["stock.warehouse"].search([("company_id", "=", env.company.id)], limit=1)
source = warehouse.lot_stock_id
target = demo("location_chemistry")
marker = "lab_supply_management.demo_completed_transfer"
transfer = env.ref(marker, raise_if_not_found=False)
if transfer:
    print("Existing example: %s | %s | %s" % (transfer.origin, transfer.name, transfer.state))
else:
    initial = available(source), available(target)
    request = env["lab.supply.request"].with_user(demo("staff")).create({
        "department_id": demo("chemistry").id,
        "required_date": fields.Date.today() + timedelta(days=5),
        "justification": "Resupply the Clinical Chemistry teaching bench after a stock count.",
        "line_ids": [Command.create({"product_id": product.id, "quantity": 6})],
    })
    request.action_submit()
    request.with_user(demo("manager")).action_approve()
    buyer = request.with_user(demo("buyer"))
    buyer.action_generate_rfq(demo("meridian").id)
    order = buyer.purchase_id
    order.button_confirm()
    receipt = order.picking_ids
    receive(receipt, 2)
    balance = order.picking_ids - receipt
    if order.order_line.qty_received != 2 or balance.move_ids.product_uom_qty != 4:
        raise RuntimeError("Unexpected partial receipt or backorder quantity.")
    receive(balance, 4)
    transfer = env["stock.picking"].with_user(demo("stock")).create({
        "picking_type_id": warehouse.int_type_id.id, "origin": request.name,
        "location_id": source.id, "location_dest_id": target.id,
        "move_ids": [Command.create({
            "product_id": product.id, "product_uom_qty": 4, "product_uom": product.uom_id.id,
            "location_id": source.id, "location_dest_id": target.id,
        })],
    })
    transfer.action_confirm()
    transfer.action_assign()
    receive(transfer, 4)
    if (available(source), available(target)) != (initial[0] + 2, initial[1] + 4):
        raise RuntimeError("Unexpected final stock balance.")
    if order.order_line.qty_received != 6 or request.state != "linked":
        raise RuntimeError("Unexpected purchase or request status.")
    env["ir.model.data"]._update_xmlids([{"xml_id": marker, "record": transfer, "noupdate": True}])
    print("Request %s | PO %s | receipt %s (2) | backorder %s (4) | transfer %s (4)" % (
        request.name, order.name, receipt.name, balance.name, transfer.name,
    ))
    print("WH/Stock %g -> %g | Clinical Chemistry %g -> %g" % (
        initial[0], available(source), initial[1], available(target),
    ))
    env.cr.commit()
