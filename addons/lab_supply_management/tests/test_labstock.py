from datetime import timedelta

from odoo import Command, fields
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import Form, TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestLabStock(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Request = cls.env["lab.supply.request"]
        cls.Request._seed_demo()

        def demo(key):
            return cls.env.ref("lab_supply_management.demo_" + key)

        cls.staff = demo("staff")
        cls.manager = demo("manager")
        cls.buyer = demo("buyer")
        cls.stock = demo("stock")
        cls.department = demo("chemistry")
        cls.location = demo("location_chemistry")
        cls.supply = demo("TUBE")
        cls.vendor = demo("meridian")
        cls.other = cls.env["res.users"].with_context(no_reset_password=True).create({
            "name": "Second reviewer", "login": "test.reviewer",
            "group_ids": [Command.set([cls.env.ref("lab_supply_management.group_manager").id])],
        })
        cls.warehouse = cls.env["stock.warehouse"].search([("company_id", "=", cls.env.company.id)], limit=1)

    def _values(self, qty=6):
        return {
            "department_id": self.department.id,
            "justification": "Replenish the demonstration bench",
            "required_date": fields.Date.today() + timedelta(days=5),
            "line_ids": [Command.create({"product_id": self.supply.id, "quantity": qty})],
        }

    def _draft(self, user=None):
        return self.Request.with_user(user or self.staff).create(self._values())

    def _approved(self):
        request = self._draft()
        request.action_submit()
        request.with_user(self.manager).action_approve()
        return request

    def _purchase(self):
        request = self._approved()
        wizard = self.env["lab.rfq.wizard"].with_user(self.buyer).create({
            "request_id": request.id, "supplier_id": self.vendor.id,
        })
        action = wizard.action_confirm()
        order = self.env["purchase.order"].with_user(self.buyer).browse(action["res_id"])
        self.assertEqual(order.state, "draft")
        self.assertEqual(order.origin, request.name)
        self.assertEqual(order.partner_id, self.vendor)
        self.assertEqual(order.order_line.product_id, self.supply)
        self.assertEqual(order.order_line.product_qty, 6)
        self.assertEqual(order.order_line.product_uom_id, self.supply.uom_id)
        self.assertEqual(order.order_line.price_unit, 16)
        self.assertEqual(request.purchase_id, order)
        self.assertEqual(order.lab_request_ids, request)
        order.button_confirm()
        self.assertEqual(order.state, "purchase")
        return request, order

    def _on_hand(self, location):
        return self.env["stock.quant"]._get_available_quantity(self.supply, location, strict=True)

    def _receive(self, picking, quantity):
        picking = picking.with_user(self.stock)
        picking.move_ids.quantity = quantity
        picking.move_ids.picked = True
        action = picking.button_validate()
        if isinstance(action, dict) and action.get("res_model") == "stock.backorder.confirmation":
            wizard = self.env["stock.backorder.confirmation"].with_user(self.stock).with_context(
                **action["context"]
            ).create({})
            wizard.process()
        self.assertEqual(picking.state, "done")

    def test_form_sequence_and_draft_edits(self):
        form = Form(self.Request.with_user(self.staff))
        form.department_id = self.department
        form.justification = "Scheduled replenishment"
        form.required_date = fields.Date.today() + timedelta(days=4)
        with form.line_ids.new() as line:
            line.product_id = self.supply
            line.quantity = 2
        request = form.save()
        self.assertTrue(request.name.startswith("LSR/"))
        self.assertNotEqual(request.name, self._draft().name)
        self.assertEqual(request.requester_id, self.staff)
        request.write({"line_ids": [Command.update(request.line_ids.id, {"quantity": 4})]})
        self.assertEqual(request.line_ids.quantity, 4)
        request.line_ids.unlink()
        with self.assertRaises(ValidationError):
            request.action_submit()

    def test_invalid_quantity_and_details(self):
        for qty in [0, -1]:
            with self.assertRaises(ValidationError):
                self.Request.with_user(self.staff).create(self._values(qty))
        with self.assertRaises(ValidationError):
            self._draft().write({"justification": "  "})
        with self.assertRaises(ValidationError):
            self._draft().write({"required_date": fields.Date.today() - timedelta(days=2)})

    def test_role_and_record_boundaries(self):
        request = self._draft()
        self.assertFalse(request.with_user(self.manager).has_access("read"))
        request.action_submit()
        for user in [self.other, self.buyer, self.stock]:
            with self.assertRaises(AccessError):
                request.with_user(user).read(["name"])
            with self.assertRaises(AccessError):
                request.line_ids.with_user(user).read(["quantity"])
        for user in [self.staff, self.other, self.buyer]:
            with self.assertRaises(AccessError):
                request.with_user(user).action_approve()
        with self.assertRaises(AccessError):
            self.env["purchase.order"].with_user(self.staff).create({"partner_id": self.vendor.id})
        with self.assertRaises(AccessError):
            self._draft(self.buyer)
        request.with_user(self.manager).action_approve()
        self.assertTrue(request.with_user(self.buyer).has_access("read"))
        with self.assertRaises(AccessError):
            request.action_generate_rfq(self.vendor.id)

    def test_no_self_review(self):
        request = self._draft(self.manager)
        request.action_submit()
        with self.assertRaises(AccessError):
            request.action_approve()
        with self.assertRaises(AccessError):
            request.action_reject("Not permitted either")

    def test_direct_edits_and_context_defaults(self):
        model = self.Request.with_user(self.staff)
        for invalid in ({"state": "approved"}, {"requester_id": self.manager.id},
                        {"purchase_id": 1}, {"reviewer_id": self.staff.id}):
            with self.assertRaises(AccessError):
                model.create(dict(self._values(), **invalid))
        request = model.with_context(
            default_state="approved", default_requester_id=self.manager.id, default_purchase_id=123
        ).create(self._values())
        self.assertEqual(request.state, "draft")
        self.assertEqual(request.requester_id, self.staff)
        self.assertFalse(request.purchase_id)
        for invalid in ({"state": "approved"}, {"requester_id": self.manager.id}, {"name": "FAKE"}):
            with self.assertRaises(AccessError):
                request.write(invalid)

    def test_approved_header_and_children_are_immutable(self):
        request = self._approved()
        line = request.line_ids
        draft = self._draft()
        for user in [self.staff, self.manager, self.buyer]:
            with self.assertRaises(AccessError):
                request.with_user(user).write({"justification": "Altered"})
            with self.assertRaises(AccessError):
                line.with_user(user).write({"quantity": 99})
        with self.assertRaises(AccessError):
            line.write({"request_id": draft.id})
        with self.assertRaises(AccessError):
            draft.write({"line_ids": [Command.link(line.id)]})
        with self.assertRaises(AccessError):
            line.unlink()
        with self.assertRaises(AccessError):
            request.unlink()
        with self.assertRaises(AccessError):
            self.env[line._name].with_user(self.staff).create({
                "request_id": request.id, "product_id": self.supply.id, "quantity": 1,
            })

    def test_rejection_and_cancellation(self):
        request = self._draft()
        request.action_submit()
        manager = request.with_user(self.manager)
        with self.assertRaises(ValidationError):
            manager.action_reject(" ")
        self.env["lab.reject.wizard"].with_user(self.manager).create({
            "request_id": request.id, "reason": "Check existing supplies.",
        }).action_confirm()
        self.assertEqual(request.state, "rejected")
        self.assertEqual(request.rejection_reason, "Check existing supplies.")
        self.assertEqual(request.reviewer_id, self.manager)
        with self.assertRaises(UserError):
            manager.action_approve()
        draft = self._draft()
        draft.action_cancel()
        self.assertEqual(draft.state, "cancelled")
        with self.assertRaises(UserError):
            draft.action_submit()

    def test_invalid_transitions_and_duplicate_rfq(self):
        request = self._draft()
        request.action_submit()
        with self.assertRaises(UserError):
            request.action_submit()
        request.with_user(self.manager).action_approve()
        with self.assertRaises(UserError):
            request.action_cancel()
        buyer = request.with_user(self.buyer)
        with self.assertRaises(ValidationError):
            buyer.action_generate_rfq(self.staff.partner_id.id)
        buyer.action_generate_rfq(self.vendor.id)
        with self.assertRaises(UserError):
            buyer.action_generate_rfq(self.vendor.id)
        self.assertEqual(self.env["purchase.order"].search_count([("origin", "=", request.name)]), 1)
        self.assertEqual(request.state, "linked")
        self.assertEqual(buyer.purchase_id.state, "draft")

    def test_native_receipt_and_internal_delivery(self):
        source = self.warehouse.lot_stock_id
        before, destination = self._on_hand(source), self._on_hand(self.location)
        request, order = self._purchase()
        self._receive(order.picking_ids, 6)
        self.assertEqual(self._on_hand(source), before + 6)
        self.assertEqual(order.order_line.qty_received, 6)
        transfer = self.env["stock.picking"].with_user(self.stock).create({
            "picking_type_id": self.warehouse.int_type_id.id, "origin": request.name,
            "location_id": source.id, "location_dest_id": self.location.id,
            "move_ids": [Command.create({
                "product_id": self.supply.id, "product_uom_qty": 4, "product_uom": self.supply.uom_id.id,
                "location_id": source.id, "location_dest_id": self.location.id,
            })],
        })
        transfer.action_confirm()
        transfer.action_assign()
        self._receive(transfer, 4)
        self.assertEqual(self._on_hand(source), before + 2)
        self.assertEqual(self._on_hand(self.location), destination + 4)
        self.assertEqual(transfer.origin, request.name)
        self.assertEqual(request.state, "linked")

    def test_partial_delivery_and_backorder(self):
        before = self._on_hand(self.warehouse.lot_stock_id)
        request, order = self._purchase()
        receipt = order.picking_ids
        self._receive(receipt, 2)
        self.assertEqual(order.order_line.qty_received, 2)
        self.assertEqual(self._on_hand(self.warehouse.lot_stock_id), before + 2)
        backorder = order.picking_ids - receipt
        self.assertEqual(backorder.backorder_id, receipt)
        self.assertEqual(backorder.move_ids.product_uom_qty, 4)
        self._receive(backorder, 4)
        self.assertEqual(order.order_line.qty_received, 6)
        self.assertEqual(request.state, "linked")

    def test_repeat_seed_keeps_stock_and_documents(self):
        before = self._on_hand(self.warehouse.lot_stock_id)
        count = self.Request.search_count([])
        self.Request._seed_demo()
        self.assertEqual(self.Request.search_count([]), count)
        self.assertEqual(self._on_hand(self.warehouse.lot_stock_id), before)
        self.assertEqual(self.env["stock.warehouse.orderpoint"].search_count([
            ("product_id", "=", self.supply.id)
        ]), 1)

    def test_multiple_lines_and_native_purchase_access(self):
        request = self._draft()
        other = self.env.ref("lab_supply_management.demo_GLOVE")
        request.write({"line_ids": [Command.create({"product_id": other.id, "quantity": 3})]})
        request.action_submit()
        request.with_user(self.manager).action_approve()
        request.with_user(self.buyer).action_generate_rfq(self.vendor.id)
        order = request.purchase_id.with_user(self.buyer)
        self.assertEqual({line.product_id.id: line.product_qty for line in order.order_line},
                         {self.supply.id: 6, other.id: 3})
        self.assertFalse(order.with_user(self.staff).has_access("write"))
        self.assertFalse(order.with_user(self.stock).has_access("write"))
        with self.assertRaises(AccessError):
            request.with_user(self.buyer).write({"purchase_id": False})

    def test_sample_sales_quotation_creates_delivery(self):
        if "sale.order" not in self.env:
            self.skipTest("Supplementary Sales application is optional.")
        sale = self.env.ref("lab_supply_management.demo_quotation")
        self.assertEqual(sale.state, "draft")
        sale.action_confirm()
        self.assertEqual(sale.state, "sale")
        self.assertEqual(sale.picking_ids.picking_type_id.code, "outgoing")
        self.assertEqual(sale.picking_ids.move_ids.product_id, sale.order_line.product_id)
