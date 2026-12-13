# Verification record

Verified locally on 13 December 2026 using Windows 11, Docker Desktop, Compose 5.8.1, Odoo Community 19.0-20261203 and PostgreSQL 16.15. The data is synthetic. References below come from this run. A new database can allocate different numbers.

## Automated checks

The final tagged Odoo run on `labstock_test` reported **13 tests, 0 failures, 0 errors**. The launcher checks both the exit code and a positive test count. The local detailed log stays outside Git at `.local/tests.log`.

A second check started with an empty, disposable PostgreSQL database. Odoo installed the full application set and loaded the custom addon in the same invocation. All 13 tests passed again with zero failures and errors. The disposable database was removed after verification.

For publication, the suite was rerun against the existing test database. The Odoo test runner reported `0 failed, 0 error(s) of 13 tests`. A separate installation check used only tracked files, fresh generated passwords and empty PostgreSQL and Odoo volumes. It used its own Compose project, loopback port and subnet to protect the existing demonstration.

| Publication check | Observed result |
| --- | --- |
| Run Setup and Check in the clean copy | Local admin authentication succeeded and all seven target modules were installed. |
| Inspect the newly provisioned database | Five starter requests, eight stock-tracked supplies and eight reordering rules. |
| Run Walkthrough twice | The first run produced two receipts and one internal transfer. The second reused that transfer. |
| Check the underlying stock balances | Four racks at Clinical Chemistry and fourteen in WH/Stock. |
| Sign in as the inventory officer in Chromium | The completed transfer showed the correct source request, locations and four racks. |

| Area | Cases | Assertions exercised |
| --- | ---: | --- |
| Form and validation | 2 | Actual Odoo Form save, numbering, line editing, empty submission, zero and negative quantities, blank purpose and invalid dates |
| Authorization | 4 | Record and line visibility, native purchase denial, self-review, forged protected fields and defaults, approved header and line protection |
| Decisions and RFQs | 3 | Rejection reason, cancellation, invalid transitions, vendor validation, duplicate conversion and multi-line copying |
| Inventory | 2 | Confirmed order, full receipt, transfer, partial receipt, linked backorder and final quantities |
| Repeatability and Sales | 2 | Repeated seed without extra requests, stock or reorder rules, and quotation confirmation producing an outgoing delivery |

Run the checks from the repository root after setup.

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\Check.ps1
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\Test.ps1
Select-String -LiteralPath .local/tests.log -Pattern 'odoo.tests.result:'
```

[Test.ps1](../scripts/Test.ps1) starts a one-off Odoo process with the test database filter. The [TransactionCase suite](../addons/lab_supply_management/tests/test_labstock.py) uses real ORM records and distinct users. Odoo rolls test changes back. The live walkthrough deliberately commits a separate example in `labstock`.

An initial form-save failure revealed that the required readonly reference had no value on an unsaved form. The fix provided a placeholder while keeping sequence assignment server-side. The final suite includes a regression test for this case.

## Persistent end-to-end exercise

[Walkthrough.ps1](../scripts/Walkthrough.ps1) runs [the role-based exercise](../scripts/walkthrough.py). The staff user submitted six racks of test tubes, the assigned manager approved and the buyer created and confirmed the document. The inventory user handled both receipts and the internal transfer.

| Event | Document | WH/Stock | WH/Clinical Chemistry | PO received |
| --- | --- | ---: | ---: | ---: |
| Opening balance | LAB-TUBE | 12 | 0 | — |
| Approved request and confirmed PO | LSR/2026/00006 → P00002 | 12 | 0 | 0 |
| Partial receipt | WH/IN/00001 | 14 | 0 | 2 |
| Backorder received | WH/IN/00002 | 18 | 0 | 6 |
| Internal transfer | WH/INT/00001 | 14 | 4 | 6 |

The final 18 racks equal 12 opening plus 6 received. The request remains **Purchase Order Linked**. The PO's received column shows six, and the chatter records both quantity changes. The original linked starter request retains its separate draft RFQ P00001.

![Inventory officer viewing the completed transfer of four racks to Clinical Chemistry](images/internal-transfer.png)

The [review screen](images/manager-review.png) shows a separate pending request. The [purchase order](images/purchase-order.png) and the transfer above demonstrate the completed example in two local installations. All names and business data in the screenshots come from the synthetic training records. The captures contain only the application window and no browser profile, credentials or embedded text metadata.

### Independent reconciliation

The following read-only checks use the dedicated database container. The first query joins the relational purchase link. The second checks operational source references. The third checks current on-hand units by internal location.

```powershell
docker compose exec -T db psql -U labstock -d labstock -c "SELECT r.name, r.state, p.name AS purchase, p.state AS po_state FROM lab_supply_request r LEFT JOIN purchase_order p ON p.id = r.purchase_id ORDER BY r.name"
docker compose exec -T db psql -U labstock -d labstock -c "SELECT name, origin, state FROM stock_picking ORDER BY name"
docker compose exec -T db psql -U labstock -d labstock -c "SELECT l.complete_name, q.quantity FROM stock_quant q JOIN stock_location l ON l.id = q.location_id JOIN product_product p ON p.id = q.product_id WHERE p.default_code = 'LAB-TUBE' AND l.usage = 'internal' ORDER BY 1"
```

## Browser and lifecycle checks

- Signed in through Chromium using all four training roles. Inspected the staff list and new form, manager review form, buyer queue and supplier dialog, and Inventory overview with receipts, internal transfers and delivery orders.
- Followed the linked request into its native PO and checked the reverse reference, six received units and two quantity changes. See the [manager screen](images/manager-review.png) and [purchase screen](images/purchase-order.png).
- Opened the kanban and pivot. The staff pivot counted six requests, four in Clinical Chemistry and two in Microscopy. Browser checks covered navigation and rendering. Workflow mutations ran through the ORM and native wizards.
- Verified installation and module upgrade, including the security data, sequence, views and menus. Repeated provisioning preserved the existing records. The administrator login and seven installed module checks passed through [Check.ps1](../scripts/Check.ps1).
- Captured the request, PO, picking and test-tube balance snapshot. Stopped both services, ran Setup again and reran the walkthrough. The existing transfer was found. The pre- and post-restart snapshots matched, and both services returned to healthy status.

## Boundaries of the results

The suite covers sequential attempts to generate a second RFQ. It does not simulate simultaneous buyers, high traffic, production backup recovery, mail delivery, jurisdiction-specific accounting or an exhaustive multi-company rollout. The inventory example uses one warehouse. The sales test checks order confirmation and delivery creation only.
