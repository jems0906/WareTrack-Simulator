# User Training Guide: WareTrack Simulator

## Introduction
This guide will help you use the WareTrack Simulator to manage basic warehouse operations.

## Main Features
- **Login and Role Access**: Authenticate and perform actions based on your assigned role.
- **Receive Shipments**: Enter incoming SKUs and assign them to warehouse locations.
- **Store Inventory**: View and manage on-hand inventory by location.
- **Create Orders and Pick Lists**: Create order demand and view generated pick lines.
- **Ship Orders**: Mark orders as shipped and update inventory.
- **QA Test Report**: Run the automated end-to-end test and review pass/fail by step.
- **Audit Logs**: Admin users can review login attempts and warehouse actions.

## How to Use
1. **Login**:
	- Use one of the provided demo accounts.
	- Click `Login`.
2. **Open Operations view** in the app.
3. **Receive inventory** (receiver/admin only):
	- Enter SKU, quantity, and location.
	- Click `Receive`.
4. **Create an order** (receiver/admin only):
	- Enter order SKU and quantity.
	- Click `Create Order`.
5. **Generate pick list** (picker/shipper/admin):
	- Enter the order ID.
	- Click `View Pick List`.
6. **Pick order** (picker/admin):
	- Click `Pick`.
7. **Ship order** (shipper/admin):
	- Click `Ship`.
8. **Run QA test report** (admin only):
	- Switch to `QA Test Report`.
	- Click `Run E2E Tests`.
	- Review each step status (`PASS` or `FAIL`).
9. **View audit logs** (admin only):
	- Switch to `Audit Logs`.
	- Set a row limit if needed.
	- Click `Load Logs`.
	- Review actor, action, status, details, and timestamp.

## Tips
- Use `Refresh Data` to update inventory and order tables.
- Pick is only allowed for `pending` orders.
- Ship is only allowed for `picked` orders.
- Buttons are enabled/disabled automatically based on logged-in role.
