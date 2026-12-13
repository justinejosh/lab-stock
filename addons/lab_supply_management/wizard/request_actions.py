from odoo import fields, models


class LabRejectWizard(models.TransientModel):
    _name = "lab.reject.wizard"
    _description = "Reject a Laboratory Request"

    request_id = fields.Many2one("lab.supply.request", required=True, readonly=True)
    reason = fields.Text(required=True, string="Rejection Reason")

    def action_confirm(self):
        self.ensure_one()
        self.check_access("read")
        self.request_id.action_reject(self.reason)
        return {"type": "ir.actions.act_window_close"}


class LabRfqWizard(models.TransientModel):
    _name = "lab.rfq.wizard"
    _description = "Select a Laboratory Supplier"

    request_id = fields.Many2one("lab.supply.request", required=True, readonly=True)
    supplier_id = fields.Many2one("res.partner", required=True, domain=[("supplier_rank", ">", 0)])

    def action_confirm(self):
        self.ensure_one()
        self.check_access("read")
        return self.request_id.action_generate_rfq(self.supplier_id.id)
