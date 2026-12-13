from odoo import fields, models


class PurchaseOrder(models.Model):
    _inherit = "purchase.order"

    lab_request_ids = fields.One2many(
        "lab.supply.request", "purchase_id", string="Laboratory Requests", readonly=True,
        copy=False, groups="lab_supply_management.group_procurement",
    )
