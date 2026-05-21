# Test Cases: WareTrack Simulator

## End-to-End Test Scenarios

### 0. Authentication and Roles
- Input: Valid and invalid credentials
- Action: Login using `/auth/login` and call protected APIs with bearer token
- Expected: Valid credentials succeed, invalid credentials return `401`

### 1. Receive Shipment
- Input: New SKUs and quantities
- Action: Assign to locations
- Expected: Inventory updated, SKUs visible in correct locations

### 2. Create Order
- Input: Existing SKU with sufficient quantity
- Action: Create order using SKU and requested quantity
- Expected: Order status is `pending`, order appears in order list

### 3. Generate Pick List
- Input: Existing `pending` order ID
- Action: Request pick list
- Expected: Pick list returns SKU, quantity, and source location

### 4. Pick Order
- Input: Pick list
- Action: Simulate picking
- Expected: Inventory decremented, order status becomes `picked`

### 5. Ship Order
- Input: Picked order
- Action: Mark as shipped
- Expected: Order status is 'shipped', inventory reflects shipment

### 6. Inventory Tracking
- Action: View inventory after each operation
- Expected: Real-time accuracy

### 7. Negative - Insufficient Inventory
- Input: Order quantity greater than on-hand stock
- Action: Attempt to create order
- Expected: API rejects request with `400 Insufficient inventory`

### 8. Negative - Unauthorized Role Action
- Input: Picker account token
- Action: Attempt to call `/receive`
- Expected: API rejects request with `403` due to role restrictions

### 9. Security - Account Lockout
- Input: Repeated invalid password attempts for the same username
- Action: Submit failed login requests up to lockout threshold and retry
- Expected: Account returns `423` locked status after threshold is reached

### 10. Audit - Admin Log Access
- Input: Valid admin token
- Action: Request `GET /audit-logs`
- Expected: API returns auth and warehouse action history with status and timestamps
