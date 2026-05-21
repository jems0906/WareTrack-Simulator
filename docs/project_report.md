# Project Report: WareTrack Simulator

## Design Decisions
- **Backend**: FastAPI was selected for clear endpoint definitions and lightweight development.
- **Frontend**: React was used to separate operational workflows from QA test reporting in one app.
- **Database**: SQLAlchemy models implement a SQL-style warehouse schema with `locations`, `skus`, and `orders`.
- **Workflow model**: Order status transitions are enforced as `pending -> picked -> shipped`.
- **Security model**: Bearer-token authentication with role-based authorization for receiver/picker/shipper/admin flows.
- **Credential handling**: User passwords are stored as PBKDF2-SHA256 hashes and validated with constant-time comparisons.
- **Testing**: Automation was added both as a backend E2E script and as a UI QA report view.

## Architecture Summary
- API layer: [backend/routes.py](backend/routes.py)
- Persistence layer: [backend/models.py](backend/models.py), [backend/database.py](backend/database.py)
- User interface: [frontend/src/App.js](frontend/src/App.js)

## Key Tradeoffs
- SQLite is used for portability and easy setup; schema remains compatible with SQL Server-style relational design.
- The current order model supports one SKU per order for simplicity and quick demo use.
- Authentication was intentionally excluded to keep focus on warehouse workflows.

## Key Workflows
- Receive shipments and assign to bin locations.
- Create customer orders against available on-hand inventory.
- Generate pick list details by order.
- Pick and ship orders while updating inventory in real time.

## Next Steps
- Add multi-line order support (multiple SKUs in one order).
- Add role-based access (receiver, picker, shipper, admin).
- Add dashboard KPIs (fill rate, pick accuracy, cycle time).
