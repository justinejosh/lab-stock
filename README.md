# LabStock ERP | Laboratory Inventory and Procurement

**Odoo 19 Community** · Python · Odoo ORM · XML · PostgreSQL 16 · Docker Compose

LabStock follows a laboratory supply request from a staff member's justification through departmental approval, purchasing, receiving and internal distribution. A custom Odoo addon handles the approval process. Odoo Purchase and Inventory handle the orders and stock movements.

[Run locally](#run-locally-on-windows) · [Follow a purchase](#demonstration) · [Test evidence](docs/verification.md) · [Code guide](docs/implementation.md) · [Interview guide](docs/interview.md)

**Verified locally** · [13 automated tests passed](docs/verification.md) · [Request review](docs/images/manager-review.png) · [Purchase order](docs/images/purchase-order.png) · [Internal transfer](docs/images/internal-transfer.png)

## Business problem

Staff need to request supplies without having purchase authority. Managers need to see the reason, quantities and deadline. Buyers and storekeepers need to distinguish what was requested, ordered, delivered and distributed. The example below shows a manager reviewing an urgent request from Microscopy.

![Manager reviewing a submitted request for slides and gloves](docs/images/manager-review.png)

## What the project demonstrates

| Business need | Implementation |
| --- | --- |
| Submit and prioritize a list of supplies | The custom [Laboratory Supply Management](addons/lab_supply_management) app records an owner, department, due date, justification and product lines. |
| Separate approval from procurement | The assigned manager reviews the submission. A buyer selects the supplier and generates one draft request for quotation (RFQ) from an approved request. |
| Track stock and shortages | Odoo Inventory manages one warehouse, two lab locations, counts, manual min/max rules, receipts, backorders and transfers. |
| Maintain vendor terms | Contacts and Purchase hold suppliers, supplier prices, lead times, RFQs and confirmed orders. |
| Review workload | Native Odoo views provide search, status filters, a kanban board and a department-by-status pivot. |
| Connect Sales and Inventory | A sample quotation uses the same products. Confirmation creates an outgoing delivery. |

### Business flow

```mermaid
flowchart TD
    D[Draft] -->|Staff submits| S[Submitted]
    D -->|Withdraw| C[Cancelled]
    S -->|Withdraw| C
    S -->|Manager gives reason| R[Rejected]
    S -->|Manager approves| A[Approved]
    A -->|Buyer selects vendor| Q[Draft RFQ linked to request]
    Q -->|Confirm| P[Purchase order]
    P --> I[Validate incoming delivery]
    I -->|Outstanding units| B[Backorder]
    B -->|Next delivery| I
    I -->|Received units| W[WH/Stock]
    W -->|Internal transfer| T[Laboratory location]
```

**Purchase Order Linked** means a purchase document exists. Inventory records determine how much has arrived. The original request remains locked after submission and retains its link through partial receipts.

## Run locally on Windows

Install Git and Docker Desktop with Linux containers and Docker Compose. Start Docker Desktop and open Windows PowerShell in a writable parent folder. Odoo and PostgreSQL run inside Docker.

### First installation

Clone into a new folder. If you already have a checkout, open PowerShell in its root and skip these two commands.

```powershell
git clone https://github.com/justinejosh/lab-stock.git 'LabStock Odoo'
Set-Location -LiteralPath '.\LabStock Odoo'
```

The default Compose project is `labstock`. Before setup, check that the project name, local port `8169` and Docker subnet `10.216.73.0/24` are available. For a port or subnet conflict, run `powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\Initialize.ps1` first and change `LABSTOCK_PORT` or `LABSTOCK_SUBNET` in the generated `.env`. Keep the generated secrets private.

```powershell
docker version
docker compose version
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\Setup.ps1
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\Check.ps1
```

The first run can take several minutes while Docker downloads pinned images and Odoo initializes the applications. [Check.ps1](scripts/Check.ps1) verifies a local login and seven installed modules.

### Sign in

Open [http://127.0.0.1:8169](http://127.0.0.1:8169) or your configured port. **Use a local training account.** Enter its username in Odoo's **Email** field. Open `.env` privately and copy only the value after the matching `=` sign into **Password**. Start with `lab.staff` to see the request queue or `admin` to explore the installed applications.

| Sign in as | Password entry in local `.env` | Scope |
| --- | --- | --- |
| `lab.staff` | `DEMO_PASSWORD` | Own requests, draft edits, submission and withdrawal |
| `lab.manager` | `DEMO_PASSWORD` | Staff rights plus non-draft reviews in assigned departments. Self-review is blocked. |
| `lab.buyer` | `DEMO_PASSWORD` | Approved and linked requests, vendor selection, native Purchase User |
| `lab.stock` | `DEMO_PASSWORD` | Native Inventory User, receipts and transfers |
| `admin` | `ODOO_ADMIN_PASSWORD` | Configuration, department assignments, users and reports |

[Setup](scripts/Setup.ps1) generates secrets from [.env.example](.env.example), creates the configuration, installs or upgrades the addon, loads synthetic records and starts the web service. It reapplies the local account passwords from `.env` on each run. Only the four training accounts share a demo password. The administrator, database and database-manager secrets are independent. Keep `.env` and `config/odoo.conf` out of commits and screen recordings.

### Operation and recovery

For an initialized checkout, start the services and check their health. Run `docker compose stop` when finished.

```powershell
docker compose up -d --wait
docker compose ps
docker compose logs --tail 60 odoo
```

- PostgreSQL initializes its role and databases only on an empty volume. Preserve `.env` with the volumes. Changing a password in the file alone does not rotate an existing database role.
- Compose owns `labstock_postgres-data` and `labstock_odoo-data`. Avoid volume removal. Back up both PostgreSQL and the matching filestore before destructive maintenance.
- After a module change, rerun Setup to update the registry and XML views. If initialization fails, inspect the first exception in the console or service logs and rerun Setup after correcting it.

## Demonstration

**Fast path** — Leave a completed example alongside the five starter requests. This optional script changes only the dedicated training database. Subsequent runs find the existing transfer and leave quantities unchanged.

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\Walkthrough.ps1
```

The script prints the references it created. Sign in as the buyer, filter **LabStock → Supply Requests → Purchase Linked**, and open the Clinical Chemistry request for six racks of test tubes. Follow **RFQ / Purchase Order** to the native document. Check the received column and the two quantity changes in the chatter. Use Inventory to find the receipts by PO reference and the internal transfer by request reference.

![Purchase order with its request reference and native receipt history](docs/images/purchase-order.png)

In the completed example, the first delivery supplied two racks and the backorder supplied four. The storekeeper then transferred four racks to Clinical Chemistry. The [completed internal transfer](docs/images/internal-transfer.png) carries the original request reference in **Source Document**. Warehouse stock rose from 12 to 14 racks and the department received four.

**Hands-on path** — Use separate browser profiles or sign out between roles.

1. As staff, open **LabStock → Supply Requests → New**. Select Microscopy, enter a future date and justification, then add two boxes of microscope slides. Save and submit. Note the reference.
2. As manager, open the **Pending** filter. Choose the submitted record and approve it. To demonstrate rejection, use another pending request and enter a reason.
3. As buyer, choose **Approved → Prepare RFQ**. Select Meridian Lab Supplies, create the RFQ, review price and planned date, then confirm. Keep the PO reference.
4. As inventory officer, open **Inventory → Overview → Receipts**. Locate the PO, set one unit as received and validate. Create a backorder for the other unit. Validate that receipt separately.
5. Under **Internal Transfers**, move one unit from **WH/Stock** to **WH/Microscopy**. Enter the request reference in **Source Document** for traceability. Confirm availability and validate.
6. As administrator, review Inventory's stock and replenishment reports. Gloves start at 4 against a minimum of 10 and slides at 3 against 6. Reordering uses manual review. Open Sales to inspect the draft quotation for North Quay Training Centre.

## Architecture and data model

```mermaid
flowchart TB
    Browser[Local browser] -->|127.0.0.1 port 8169| Web[Odoo 19 Community]
    Addon[Python models and XML views] -->|Read-only addon mount| Web
    Web -->|Odoo ORM| DB[(PostgreSQL 16)]
    Web --> Files[Odoo data volume]
    DB --> Storage[PostgreSQL volume]
```

[Compose](compose.yaml) isolates the `labstock` services and network. PostgreSQL has no published host port. The application role owns `labstock` and `labstock_test` and has no superuser or database-creation rights. The Odoo server filters web access to the training database. The tagged test runner explicitly selects the other database.

```mermaid
erDiagram
    RES_USERS ||--o{ LAB_DEPARTMENT : manages
    RES_USERS ||--o{ LAB_SUPPLY_REQUEST : requests
    LAB_DEPARTMENT ||--o{ LAB_SUPPLY_REQUEST : owns
    LAB_SUPPLY_REQUEST ||--o{ LAB_SUPPLY_REQUEST_LINE : contains
    PRODUCT_PRODUCT ||--o{ LAB_SUPPLY_REQUEST_LINE : identifies
    LAB_SUPPLY_REQUEST o|--o| PURCHASE_ORDER : links
    RES_PARTNER ||--o{ PURCHASE_ORDER : supplies
    PURCHASE_ORDER ||--o{ PURCHASE_ORDER_LINE : contains
    PURCHASE_ORDER_LINE o|--o{ STOCK_MOVE : generates
    STOCK_PICKING o|--o{ STOCK_MOVE : groups
    STOCK_LOCATION ||--o{ STOCK_QUANT : holds
    PRODUCT_PRODUCT ||--o{ STOCK_QUANT : counted
```

## Verification

The [13 Odoo tests](addons/lab_supply_management/tests/test_labstock.py) cover form validation, role boundaries, self-review, immutable approvals, duplicate RFQs, multi-line purchases, receipts, backorders, internal transfers, repeatable data and Sales. Run them after setup.

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\Test.ps1
```

The suite runs against `labstock_test`. Read the summary in PowerShell and the detailed log at `.local/tests.log`. The [verification record](docs/verification.md) covers installation, browser checks, stock reconciliation and restart results.

## Limits and next steps

- One request maps to one RFQ, with no automatic replacement for a cancelled PO. A rejected or cancelled request is terminal. Submit a new request when necessary.
- An assigned manager cannot approve their own submission. The demo assigns one manager to both departments. Configure another eligible reviewer before using a manager as requester.
- Native buyers retain Odoo's general purchasing permissions. The custom controls apply to the link from LabStock. Inventory access follows native company-level permissions. Department-level location isolation is outside this MVP.
- Internal transfers use a source reference. The app does not reserve stock against individual requests or determine fulfillment. Prices, taxes and currency are training defaults.
- Potential extensions include separate issue tracking by request line, delegated review, supplier splits, cancellation recovery and tests with concurrent buyers.

## Author and project status

Justine Josh Larona — Computer Science student focused on ERP implementation and business systems. [LinkedIn](https://www.linkedin.com/in/justine-josh-larona-79428a36a/)

This independent portfolio project was developed locally with AI assistance. The source, training scenarios and verification notes are included here for review. The Docker setup is intended for local demonstration with fictional data. A production rollout would require separate security, operational and accounting reviews.

## License and attribution

Original project code is available under [GNU LGPL v3](LICENSE), which incorporates [GNU GPL v3](COPYING). Odoo Community and its interface belong to their respective contributors. Screenshots show the local training database. Odoo and PostgreSQL are obtained separately from [the official Odoo image](https://hub.docker.com/_/odoo) and [the official PostgreSQL image](https://hub.docker.com/_/postgres). This independent portfolio project is unaffiliated with Odoo S.A.
