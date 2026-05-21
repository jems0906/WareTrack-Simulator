# WareTrack Simulator (WMS-like Web App)

## Overview
This project is a small warehouse management system (WMS) simulation web app. It demonstrates basic warehouse operations: receiving, storing, picking, and shipping. The backend is built with FastAPI (Python), the frontend uses HTML/Bootstrap with JavaScript, and the database uses a SQL Server-style schema (SQLite for development).

## Features
- Receive shipments and assign to locations
- Create orders and generate pick lists
- Simulate order picking and shipping status transitions
- Track on-hand inventory in real time
- Ship orders
- End-to-end test automation for receive -> order -> pick list -> pick -> ship
- In-app QA test report page with pass/fail rows
- Admin audit log tab for reviewing auth and warehouse activity
- Authentication (login/logout) and role-based authorization
- Password hashing (PBKDF2-SHA256) for stored credentials
- Expiring bearer tokens (default 3600s TTL)
- Login rate limiting and temporary account lockout
- Audit logging for auth and warehouse actions
- Project report, QA report, test cases, and user training guide included

## Structure
- `/backend`: FastAPI backend, database models, and API
- `/frontend`: HTML/Bootstrap frontend UI with Operations and QA Test Report views
- `/docs`: project report, QA report, test cases, and training guide

## Demo Users
- `admin` / `admin123`
- `receiver` / `receiver123`
- `picker` / `picker123`
- `shipper` / `shipper123`

## Role Permissions
- `receiver`: receive shipments, create orders, view inventory/orders
- `picker`: view pick list, pick orders, view inventory/orders
- `shipper`: view pick list, ship orders, view inventory/orders
- `admin`: full access, including running QA workflow from UI

## Getting Started
1. **Backend**
   - Install dependencies: `pip install -r backend/requirements.txt`
   - Run server: `python -m uvicorn backend.main:app --reload --port 8002`
   - Run backend E2E test script: `python backend/test_wms.py`
2. **Frontend (HTML/Bootstrap)**
   - Start a static web server from `frontend/public`
   - Example: `python -m http.server 5500`
   - Open: `http://localhost:5500`
   - Optional integrated mode: open `http://localhost:8002/ui` (served by FastAPI)

## Deploy to Render
1. Push this repository to GitHub.
2. In Render, create a new Blueprint and select this repo.
3. Render will detect `render.yaml` and provision one Python web service.
4. After deploy, open `<your-render-url>/ui` for the frontend.
5. API endpoints are available at `<your-render-url>/...`.

## API Endpoints
- `POST /auth/login` - Login and obtain bearer token
- `POST /auth/refresh` - Rotate refresh token and issue new access token
- `GET /auth/me` - Get current authenticated user
- `POST /auth/logout` - Invalidate bearer token
- `GET /audit-logs` - Admin-only audit trail query
- `POST /receive` - Receive inventory and assign location
- `GET /inventory` - Current on-hand inventory
- `POST /order` - Create pending order
- `GET /orders` - List all orders
- `GET /pick-list/{order_id}` - View pick lines for an order
- `POST /pick` - Mark order as picked and decrement inventory
- `POST /ship` - Mark picked order as shipped

## Auth Notes
- Default token TTL is 3600 seconds.
- Default refresh token TTL is 86400 seconds.
- Login lockout defaults: 5 failed attempts within 300s locks account for 900s.
- Set `WMS_TOKEN_TTL_SECONDS` to override token expiration.
- Set `WMS_REFRESH_TOKEN_TTL_SECONDS` to override refresh token expiration.
- Set `WMS_LOGIN_ATTEMPT_WINDOW_SECONDS`, `WMS_MAX_LOGIN_ATTEMPTS`, and `WMS_LOCKOUT_SECONDS` to tune lockout behavior.
- Session records are persisted in the database, so active sessions survive API restarts until expiry/revocation.

## VS Code Tasks
- `Run WMS App Stack` - Starts backend (`8002`) and frontend static server (`5500`)
- `Run WMS E2E Test` - Runs receive -> order -> pick list -> pick -> ship automation

## VS Code Debug
- Launch profile: `Debug WMS Backend (8002)` in `.vscode/launch.json`
- Recommended extensions are listed in `.vscode/extensions.json`

## Documentation
- Project report: `docs/project_report.md`
- QA report: `docs/qa_report.md`
- Test cases: `docs/test_cases.md`
- User training guide: `docs/user_training_guide.md`
