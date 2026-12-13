import math

from odoo import Command, api, fields, models, _
from odoo.exceptions import AccessError, UserError, ValidationError


class LabSupplyRequest(models.Model):
    _name = "lab.supply.request"
    _description = "Laboratory Supply Request"
    _check_company_auto = True
    _order = "priority desc, required_date, id desc"

    name = fields.Char(string="Reference", required=True, readonly=True, copy=False, default="New")
    requester_id = fields.Many2one(
        "res.users", string="Requested by", required=True, readonly=True,
        default=lambda self: self.env.user, check_company=True, ondelete="restrict",
    )
    company_id = fields.Many2one(
        "res.company", required=True, readonly=True, default=lambda self: self.env.company,
    )
    department_id = fields.Many2one(
        "lab.department", required=True, check_company=True, ondelete="restrict", index=True,
    )
    approver_id = fields.Many2one(related="department_id.manager_id", string="Assigned Manager")
    request_date = fields.Date(required=True, default=fields.Date.context_today, readonly=True)
    required_date = fields.Date(string="Required by", required=True)
    justification = fields.Text(required=True)
    priority = fields.Selection([("0", "Normal"), ("1", "Urgent")], default="0", required=True)
    state = fields.Selection([
        ("draft", "Draft"), ("submitted", "Submitted"), ("approved", "Approved"),
        ("rejected", "Rejected"), ("linked", "Purchase Order Linked"), ("cancelled", "Cancelled"),
    ], string="Status", default="draft", required=True, readonly=True, index=True, copy=False, group_expand=True)
    line_ids = fields.One2many("lab.supply.request.line", "request_id", string="Supplies", copy=True)
    reviewer_id = fields.Many2one("res.users", string="Reviewed by", readonly=True, copy=False)
    reviewed_at = fields.Datetime(readonly=True, copy=False)
    rejection_reason = fields.Text(readonly=True, copy=False)
    purchase_id = fields.Many2one(
        "purchase.order", string="RFQ / Purchase Order", check_company=True,
        readonly=True, copy=False, ondelete="restrict",
    )
    line_revision = fields.Integer(readonly=True, copy=False)

    _unique_name = models.Constraint("UNIQUE(name)", "The request reference must be unique.")
    _unique_purchase = models.Constraint(
        "UNIQUE(purchase_id)", "A purchase order can only be linked to one supply request."
    )
    _valid_link = models.Constraint(
        "CHECK((state = 'linked') = (purchase_id IS NOT NULL))",
        "A linked request must have a purchase document.",
    )
    _editable = frozenset({"department_id", "required_date", "justification", "priority", "line_ids"})

    @api.constrains("request_date", "required_date", "justification")
    def _check_details(self):
        for request in self:
            if request.required_date < request.request_date:
                raise ValidationError(_("The required date cannot precede the request date."))
            if not (request.justification or "").strip():
                raise ValidationError(_("Explain why the supplies are needed."))

    @api.model
    def _validate_commands(self, commands, existing=()):
        # A caller must never be able to move a line from another request.
        for command in commands or []:
            if command[0] == Command.CREATE:
                continue
            if command[0] not in (Command.UPDATE, Command.DELETE, Command.UNLINK) or command[1] not in existing:
                raise AccessError(_("Only edit or remove lines that belong to this draft."))

    @api.model_create_multi
    def create(self, vals_list):
        prepared = []
        for values in vals_list:
            if values.keys() - self._editable - {"requester_id", "company_id", "request_date", "state"}:
                raise AccessError(_("System-managed fields cannot be supplied."))
            today = fields.Date.context_today(self)
            if (values.get("requester_id", self.env.uid) != self.env.uid
                    or values.get("company_id", self.env.company.id) != self.env.company.id
                    or values.get("state", "draft") != "draft"
                    or fields.Date.to_date(values.get("request_date", today)) != today):
                raise AccessError(_("Create your own draft in the active company."))
            lines = values.get("line_ids", [])
            self._validate_commands(lines)
            # Set every protected value explicitly, including in default_* RPC contexts.
            prepared.append(dict(
                values, name=self.env["ir.sequence"].next_by_code(self._name),
                requester_id=self.env.uid, company_id=self.env.company.id,
                request_date=today, state="draft", line_ids=lines, line_revision=0,
                reviewer_id=False, reviewed_at=False, rejection_reason=False, purchase_id=False,
            ))
        return super().create(prepared)

    def _lock_owned_drafts(self):
        self.check_access("write")
        self.lock_for_update()
        for request in self:
            if request.requester_id != self.env.user or request.state != "draft":
                raise AccessError(_("You may edit only your own draft requests."))

    def write(self, vals):
        if vals.keys() - self._editable:
            raise AccessError(_("Use the request workflow to change protected fields."))
        self._lock_owned_drafts()
        if "line_ids" in vals:
            self.ensure_one()
            self._validate_commands(vals["line_ids"], self.line_ids.ids)
        return super().write(vals)

    def _touch_lines(self):
        # Update the header even for direct line RPCs so concurrent submissions
        # cannot validate an obsolete snapshot of the line collection.
        self._lock_owned_drafts()
        for request in self:
            super(LabSupplyRequest, request).write({"line_revision": request.line_revision + 1})

    @api.ondelete(at_uninstall=False)
    def _unlink_only_drafts(self):
        self._lock_owned_drafts()

    def _guard_transition(self, role, source):
        self.ensure_one()
        if not self.env.user.has_group("lab_supply_management." + role):
            raise AccessError(_("Your role cannot perform this action."))
        self.check_access("write")
        self.lock_for_update()
        if self.company_id != self.env.company:
            raise AccessError(_("Switch to the request's company first."))
        if self.state not in source:
            raise UserError(_("This request has already moved on or is in the wrong state."))

    def _validate_supplies(self):
        if not self.line_ids:
            raise ValidationError(_("Add at least one supply before submitting."))
        self.line_ids._check_supply()

    def action_submit(self):
        self._guard_transition("group_staff", {"draft"})
        self._lock_owned_drafts()
        self._validate_supplies()
        if not self.department_id.active:
            raise ValidationError(_("Choose an active department."))
        return super().write({"state": "submitted"})

    def action_cancel(self):
        self._guard_transition("group_staff", {"draft", "submitted"})
        if self.requester_id != self.env.user:
            raise AccessError(_("Only the requester may cancel this request."))
        return super().write({"state": "cancelled"})

    def _review(self, decision, reason=False):
        self._guard_transition("group_manager", {"submitted"})
        if self.requester_id == self.env.user or self.department_id.manager_id != self.env.user:
            raise AccessError(_("Only a different, assigned department manager can review this request."))
        if decision == "rejected" and not (reason or "").strip():
            raise ValidationError(_("Provide a reason for rejecting this request."))
        if decision == "approved":
            self._validate_supplies()
        return super().write({
            "state": decision,
            "reviewer_id": self.env.uid,
            "reviewed_at": fields.Datetime.now(),
            "rejection_reason": reason and reason.strip(),
        })

    def action_approve(self):
        return self._review("approved")

    def action_reject(self, reason):
        return self._review("rejected", reason)

    def action_generate_rfq(self, supplier_id):
        self._guard_transition("group_procurement", {"approved"})
        self._validate_supplies()
        # Discard unrelated default_* keys from the caller before creating native records.
        purchase = self.env["purchase.order"].with_context(
            {}, allowed_company_ids=[self.company_id.id], lang=self.env.lang,
        )
        vendor = purchase.env["res.partner"].browse(supplier_id).exists()
        if len(vendor) != 1:
            raise ValidationError(_("Choose one existing supplier."))
        vendor.check_access("read")
        if not vendor.active or vendor.supplier_rank < 1 or (vendor.company_id and vendor.company_id != self.company_id):
            raise ValidationError(_("Select an active vendor available to this company."))
        order = purchase.create({"partner_id": vendor.id, "origin": self.name, "company_id": self.company_id.id})
        lines = purchase.env["purchase.order.line"]
        lines.create([
            lines._prepare_purchase_order_line(
                line.product_id.with_env(purchase.env), line.quantity, line.uom_id.with_env(purchase.env),
                order.company_id, vendor, order,
            )
            for line in self.line_ids
        ])
        super().write({"state": "linked", "purchase_id": order.id})
        return {
            "type": "ir.actions.act_window", "name": _("Request for Quotation"),
            "res_model": "purchase.order", "res_id": order.id, "view_mode": "form", "target": "current",
        }


class LabSupplyRequestLine(models.Model):
    _name = "lab.supply.request.line"
    _description = "Laboratory Supply Request Line"
    _check_company_auto = True
    _rec_name = "product_id"

    request_id = fields.Many2one("lab.supply.request", required=True, ondelete="cascade", index=True)
    company_id = fields.Many2one(related="request_id.company_id", store=True)
    product_id = fields.Many2one(
        "product.product", string="Supply", required=True, ondelete="restrict", check_company=True,
        domain=[("purchase_ok", "=", True), ("is_storable", "=", True)],
    )
    quantity = fields.Float(required=True, default=1, digits="Product Unit")
    uom_id = fields.Many2one(related="product_id.uom_id", string="Unit")
    _positive_quantity = models.Constraint("CHECK(quantity > 0)", "Enter a positive quantity.")
    _unique_product = models.Constraint(
        "UNIQUE(request_id, product_id)", "Each supply can appear only once. Adjust its quantity instead."
    )

    @api.model
    def _validate_quantity(self, values):
        if "quantity" in values:
            quantity = float(values["quantity"] or 0)
            if not math.isfinite(quantity) or quantity <= 0:
                raise ValidationError(_("Enter a positive quantity."))

    @api.constrains("product_id", "quantity")
    def _check_supply(self):
        for line in self:
            product = line.product_id
            if not (product.active and product.purchase_ok and product.is_storable):
                raise ValidationError(_("Choose an active, purchasable, stock-tracked product."))
            unit = product.uom_id
            if (not math.isfinite(line.quantity) or line.quantity <= 0
                    or not math.isclose(unit.round(line.quantity), line.quantity, rel_tol=0, abs_tol=1e-8)):
                raise ValidationError(_("Enter a positive quantity matching the unit rounding."))

    @api.model_create_multi
    def create(self, vals_list):
        parents = self.env["lab.supply.request"]
        for values in vals_list:
            self._validate_quantity(values)
            if values.keys() - {"request_id", "product_id", "quantity"} or not values.get("request_id"):
                raise AccessError(_("Add supplies to an existing draft request."))
            parents |= self.env["lab.supply.request"].browse(values["request_id"])
        parents._touch_lines()
        return super().create(vals_list)

    def write(self, vals):
        self._validate_quantity(vals)
        if vals.keys() - {"product_id", "quantity"}:
            raise AccessError(_("Supply lines cannot be reassigned."))
        self.check_access("write")
        self.request_id._touch_lines()
        return super().write(vals)

    @api.ondelete(at_uninstall=False)
    def _unlink_only_draft_lines(self):
        self.check_access("unlink")
        self.request_id._touch_lines()
