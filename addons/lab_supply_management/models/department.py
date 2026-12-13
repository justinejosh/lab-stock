from odoo import fields, models


class LabDepartment(models.Model):
    _name = "lab.department"
    _description = "Laboratory Department"
    _check_company_auto = True
    _order = "name"

    name = fields.Char(required=True)
    active = fields.Boolean(default=True)
    company_id = fields.Many2one("res.company", required=True, default=lambda self: self.env.company)
    manager_id = fields.Many2one(
        "res.users", required=True, check_company=True, domain=[("share", "=", False)],
        ondelete="restrict", string="Approving Manager",
    )

    _unique_department = models.Constraint(
        "UNIQUE(company_id, name)", "Department names must be unique within the company."
    )
