# LabStock interview preparation

## Two-minute demonstration

Start with the submitted Microscopy request for slides and gloves. Explain who can review it and why. Switch to the buyer's linked Clinical Chemistry request for test tubes. Open the PO, point to the source reference, then reconcile six units across the two receipts. Finish with the internal transfer and the four units at Clinical Chemistry.

Keep the [verification record](verification.md) open for document references. Use the [README](../README.md) to explain what a fresh installation includes.

## Functional questions

### 1. What problem does the request solve?

A laboratory can express demand before deciding which vendor to use. The request captures the department, purpose, desired date and quantities. The manager reviews that need. The buyer handles vendor terms and commercial decisions in Purchase. Show the [request form](../addons/lab_supply_management/views/request.xml).

### 2. How would you explain an RFQ, a PO and a receipt to a requester?

An RFQ is a draft purchasing document used to obtain or review terms. A buyer confirms it as a purchase order. Inventory validates the physical arrival. The same native purchase record survives confirmation. The [conversion method](../addons/lab_supply_management/models/request.py) produces the draft and returns a form action.

### 3. Why is the request still linked after receipt?

LabStock tracks authorization and procurement linkage. Purchase quantities show receipt progress. Inventory tracks physical movement. The laboratory may still be waiting for an internal issue after all six units arrive. A future fulfillment feature would need per-line allocation and rules for returns, substitutions and cancellations. See [the walkthrough](../scripts/walkthrough.py).

### 4. How does a partial delivery affect inventory?

The first validation adds two units to WH/Stock and creates a backorder for four. The second adds the remaining four. Moving four to Clinical Chemistry changes the location breakdown while leaving the warehouse-wide total unchanged. The [partial-delivery test](../addons/lab_supply_management/tests/test_labstock.py) checks the original receipt, backorder link, remaining demand and received quantity.

### 5. How do you investigate low stock?

Check the product, unit, location, available quantity, forecast and outstanding receipts. Review the min/max rule and vendor lead time. The demo uses manual replenishment to let the buyer decide what to order. For gloves, opening stock is four boxes against a minimum of ten and a target of thirty. See [the catalog](../addons/lab_supply_management/demo/seed.py).

### 6. What happens after a rejection or a cancelled purchase?

A manager must supply a rejection reason. Staff create a new request for a revised need. Cancelling a linked native purchase preserves its traceability. The request cannot automatically generate another RFQ. A production design would define a controlled replacement or revision process. See [the transition table](implementation.md#state-and-authorization).

### 7. Can a buyer order something without a LabStock approval?

A native Purchase User retains Odoo purchasing rights. LabStock requires approval to generate an RFQ from a request or change its protected link. A company-wide rule requiring every purchase to originate from an approved request would need broader controls, including exceptions for replenishment and other procurement routes. See [groups.xml](../addons/lab_supply_management/security/groups.xml).

## Technical questions

### 8. Why use both Many2one and One2many?

A line's `request_id` stores the foreign key. The header's `line_ids` exposes all lines pointing back to it. The purchase link works the same way, with a uniqueness constraint on `purchase_id` limiting the inverse collection to one. Compare [the request model](../addons/lab_supply_management/models/request.py) and [the purchase extension](../addons/lab_supply_management/models/purchase_order.py).

### 9. How would you investigate a manager who cannot see a request?

Check the active companies, the user's groups and the assigned department manager. Verify the record has been submitted. Inspect the [ACL table](../addons/lab_supply_management/security/ir.model.access.csv) for model rights and [record rules](../addons/lab_supply_management/security/rules.xml) for row visibility. Check header and line permissions separately. Reproduce with the manager's actual role.

### 10. How does the server resist direct edits?

The public header write path accepts a small set of draft fields. The create override explicitly sets protected metadata and ignores unsafe defaults. Line creation, edits, deletion and relational commands check ownership and parent state. Private transition helpers validate group, record, state and actor before writing. Show `_guard_transition`, `_review` and `_touch_lines` in [request.py](../addons/lab_supply_management/models/request.py).

### 11. How do two buyers affect the same request?

The conversion method locks the request row and accepts only Approved. The first successful transaction stores the link. A competing transaction must contend for that lock or retry. The unique constraint prevents two requests from sharing one PO. Sequential duplicate generation was tested. Concurrent load remains a separate test case. See [test_invalid_transitions_and_duplicate_rfq](../addons/lab_supply_management/tests/test_labstock.py).

### 12. Why do the rejection and supplier screens use TransientModel?

The dialogs collect inputs for one action. Odoo can clean up temporary rows. Permanent evidence belongs on the request and purchase records. Both [wizard methods](../addons/lab_supply_management/wizard/request_actions.py) call the same server-side business methods that other clients must use.

### 13. What does the module installation order accomplish?

Dependencies register contacts, purchase and stock models before the addon extends them. The [manifest](../addons/lab_supply_management/__manifest__.py) loads groups before ACL references and window actions before menus or buttons. Upgrading the addon reloads XML and schema changes. Existing demo external IDs prevent the setup script from repeating opening adjustments.

### 14. What testing failure changed the design?

An Odoo form test caught an empty required reference before the server could generate the sequence. A readonly `New` placeholder now satisfies the unsaved form. On creation, the server still assigns a unique sequence. The [test suite](../addons/lab_supply_management/tests/test_labstock.py) preserves this regression check.

### 15. What would you verify before a production rollout?

Gather sign-off on who owns each approval, substitution rules and inventory boundaries. Validate local accounting and vendor policies, backup and restore, individual credentials, concurrent approvals, stock reconciliation, audit history and operational monitoring. The current packaging is for local demonstration.

## Résumé entry

**LabStock ERP | Odoo 19 Community, Python, PostgreSQL, Docker Compose**

Built an Odoo addon for department approvals and RFQ generation, integrated native purchasing with partial receipts and internal stock transfers, and verified authorization, inventory and sales behavior with 13 automated tests.
