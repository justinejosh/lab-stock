# Implementation guide

Start with [the request model](../addons/lab_supply_management/models/request.py) and follow a single request through the code. The example in [verification](verification.md) uses the same application methods as the form buttons.

## Installation and module structure

[The manifest](../addons/lab_supply_management/__manifest__.py) names the addon, sets version and license, and declares `contacts` and `purchase_stock` as dependencies. Purchase Stock connects Purchase to Inventory. The Windows setup separately installs Sales and its stock integration. The request addon can operate without Sales.

Odoo imports [the package](../addons/lab_supply_management/__init__.py) to register models and wizards. It then resolves XML references in manifest order. Groups precede CSV permissions. Dialog actions precede buttons that reference them. Menu entries follow their window actions. The sequence is marked `noupdate` so an upgrade preserves its counter.

[The Docker configuration](../compose.yaml) mounts the addon read-only. The virtual filesystem inside the Linux container uses `/mnt/extra-addons` regardless of spaces in the Windows path. The official Odoo entrypoint obtains connection settings from Compose. [Database initialization](../config/init-db.sh) runs only on a new volume. It gives a dedicated login ownership of the training and test databases. The web service selects only `labstock`.

## Data model and PostgreSQL

| File | Purpose |
| --- | --- |
| [department.py](../addons/lab_supply_management/models/department.py) | Company-specific departments with a designated manager and unique name. Archive old departments to preserve history. |
| [request.py](../addons/lab_supply_management/models/request.py) | Request headers, quantities, state transitions, review attribution and RFQ conversion. |
| [purchase_order.py](../addons/lab_supply_management/models/purchase_order.py) | Extends `purchase.order` in place. The inverse field displays the related LabStock reference on a native purchase form. |
| [request_actions.py](../addons/lab_supply_management/wizard/request_actions.py) | Temporary records collect a rejection reason or supplier selection. Each delegates the final decision to the persistent request. |

A `Many2one` stores the target ID. For example, `lab.supply.request.line.request_id` points to the header. The inverse `One2many`, `line_ids`, is the set of matching lines. Removing a permitted draft cascades to its children. Product deletion is restricted when a request references it. The request stores `purchase_id`, and the order's `lab_request_ids` reverses that relationship. A uniqueness constraint means the reverse collection has at most one member.

Odoo maps these models to PostgreSQL tables such as `lab_supply_request` and `lab_supply_request_line`. ORM methods validate access, handle cached field values and translate writes into SQL. `models.Constraint` supplies database safeguards for positive quantities, unique products per request, unique references, unique purchase links and agreement between link state and purchase ID. Python additionally checks dates, meaningful justification, tracked products and unit rounding. The application uses ORM calls for business writes. Verification uses read-only SQL for independent reconciliation.

## State and authorization

| Action | Allowed source | Required actor | Result |
| --- | --- | --- | --- |
| Create | New record | Staff in the active company | Draft owned by the session user |
| Submit | Draft | Owner | Submitted after line and department checks |
| Cancel | Draft or Submitted | Owner | Cancelled |
| Approve | Submitted | Assigned manager other than owner | Approved with reviewer and timestamp |
| Reject | Submitted | Assigned manager other than owner | Rejected with reviewer, timestamp and reason |
| Generate RFQ | Approved | Procurement Officer | Purchase Order Linked, native RFQ in draft |

The public action methods receive potentially untrusted records and parameters. `_guard_transition` checks group membership, model and record write access, a row lock, active company and allowed source state. Review checks the current department assignment and blocks self-review. Actions call the parent ORM implementation after their checks. The public `write` method accepts only specific draft fields. There is no privileged bypass flag in the context.

Creation sets system fields explicitly, including false values for review and purchase metadata. This prevents context defaults from pre-populating approval details. A line is independently callable through the ORM, so it also checks its parent. An update cannot move a line to another request. Header relational commands are checked against the current line IDs. Direct line edits update `line_revision` under the header lock. Concurrent edits and approval therefore contend on the same row.

### Why several security layers are necessary

1. [Groups](../addons/lab_supply_management/security/groups.xml) identify staff, managers and buyers. A manager inherits Staff. A buyer inherits native Purchase User. The inventory account uses native Inventory User.
2. [ACLs](../addons/lab_supply_management/security/ir.model.access.csv) grant model-level read, write, create and delete rights. Procurement needs write permission on the header for conversion and only read permission on request lines.
3. [Record rules](../addons/lab_supply_management/security/rules.xml) restrict eligible rows. The global company boundary intersects with the union of applicable group rules. A manager can read their own records and non-draft requests in assigned departments. Buyers see approved or linked records. Equivalent rules cover line-level reads. The configured administrator has broad visibility within allowed companies.
4. Python enforces ownership, legal transitions and field immutability even for users who can write the record. Button visibility reduces mistakes in the UI. Authorization is enforced again on the server.

The business actions use the current user's environment. The local training provisioner requires a trusted shell and creates examples under the actual demo users with `with_user`. Settings administrators remain trusted to change access rights. The demo grants no custom supply permissions to the stock account.

## How Odoo renders the screens

[Request XML](../addons/lab_supply_management/views/request.xml) defines list, form, search, kanban and pivot views for the same model. The window action chooses the view modes. [Menus](../addons/lab_supply_management/views/menus.xml) connect the action to LabStock. A form object button invokes a Python method. An action button opens a [wizard](../addons/lab_supply_management/views/wizards.xml) with the request as its default. [Purchase view inheritance](../addons/lab_supply_management/views/purchase.xml) inserts the reference alongside the vendor reference.

The kanban groups by status with dragging disabled. Users change state through workflow actions. The pivot counts requests by department and state. A request containing six units contributes one request. Review product quantities in Inventory.

## Purchase and stock integration

1. The buyer selects an active vendor available to the current company. Conversion discards unrelated context defaults and creates a draft `purchase.order` with the request reference in `origin`.
2. Odoo's `_prepare_purchase_order_line` prepares each product with its requested quantity and unit. The native helper uses vendor terms, tax mapping and scheduling. An unpriced vendor can yield zero prices. Review every RFQ before confirmation. The request deadline remains a business requirement separate from the vendor's expected date.
3. Conversion stores the purchase link in the same transaction. If conversion fails, the RPC rolls back. A locked header and the approved-state precondition serialize the normal conversion path. A repeated conversion is rejected after linking. Independently created native orders remain subject to native permissions.
4. Confirmation uses Purchase Stock to generate incoming stock moves. A partial validation can split the outstanding quantity onto a backorder. Validating the balance increases the total received quantity on the PO line.
5. Internal transfers use `stock.picking` and `stock.move`. The demonstration copies the request reference into the transfer's source document. This is a text reference, separate from the relational request-to-PO link.

## Repeatability and maintenance

[The seed](../addons/lab_supply_management/demo/seed.py) assigns stable external IDs for users, departments, products, prices, orderpoints and sample documents. Opening stock is applied through an inventory adjustment only when the product is created. Existing records keep their state. The optional [walkthrough](../scripts/walkthrough.py) persists an external ID on its completed transfer and commits once after checking balances.

The normal setup uses an explicit shell call to load only the project examples. The manifest also registers [demo XML](../addons/lab_supply_management/demo/demo.xml) for installations that opt into Odoo demonstration data. Avoid importing the examples into a business database.

Review the Odoo 19 implementation before upgrading major versions. In particular, check the native purchase line preparation helper, XML external IDs, group fields and stock backorder wizard. Useful upstream references include the [ORM](https://www.odoo.com/documentation/19.0/developer/reference/backend/orm.html), [security model](https://www.odoo.com/documentation/19.0/developer/reference/backend/security.html) and [testing framework](https://www.odoo.com/documentation/19.0/developer/reference/addons/testing.html).
