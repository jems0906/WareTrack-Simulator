const isLocalHost = ["localhost", "127.0.0.1"].includes(window.location.hostname);
const API_BASE = isLocalHost ? "http://localhost:8002" : window.location.origin;

const messageEl = document.getElementById("message");
const inventoryBody = document.querySelector("#inventoryTable tbody");
const ordersBody = document.querySelector("#ordersTable tbody");
const qaBody = document.querySelector("#qaTable tbody");
const auditBody = document.querySelector("#auditTable tbody");
const pickListCard = document.getElementById("pickListCard");
const authStatus = document.getElementById("authStatus");

let authToken = null;
let refreshToken = null;
let currentUser = null;

function getRole() {
  return currentUser?.role || null;
}

function canPerform(action) {
  const role = getRole();
  if (!role) {
    return false;
  }
  const roleMap = {
    refresh: ["admin", "receiver", "picker", "shipper"],
    receive: ["admin", "receiver"],
    createOrder: ["admin", "receiver"],
    viewPickList: ["admin", "picker", "shipper"],
    pick: ["admin", "picker"],
    ship: ["admin", "shipper"],
    runQa: ["admin"],
    viewAudit: ["admin"],
  };
  return roleMap[action].includes(role);
}

function updateRoleUi() {
  const controls = [
    ["refreshBtn", "refresh"],
    ["receiveBtn", "receive"],
    ["createOrderBtn", "createOrder"],
    ["pickListBtn", "viewPickList"],
    ["pickBtn", "pick"],
    ["shipBtn", "ship"],
    ["runQaBtn", "runQa"],
    ["loadAuditBtn", "viewAudit"],
  ];

  controls.forEach(([id, action]) => {
    const el = document.getElementById(id);
    if (el) {
      el.disabled = !canPerform(action);
    }
  });

  if (!currentUser) {
    authStatus.textContent = "Not logged in.";
  } else {
    authStatus.textContent = `Logged in as ${currentUser.username} (${currentUser.role})`;
  }
}

function showMessage(text) {
  messageEl.textContent = text;
  messageEl.classList.remove("d-none");
}

function clearMessage() {
  messageEl.classList.add("d-none");
}

async function apiGet(path) {
  return requestWithAuth("GET", path);
}

async function apiPost(path, params) {
  const query = new URLSearchParams(params).toString();
  return requestWithAuth("POST", `${path}?${query}`);
}

async function requestWithAuth(method, path, retry = true) {
  const headers = authToken ? { Authorization: `Bearer ${authToken}` } : {};
  const res = await fetch(`${API_BASE}${path}`, { method, headers });

  if (res.status === 401 && retry && refreshToken) {
    const refreshed = await refreshAccessToken();
    if (refreshed) {
      return requestWithAuth(method, path, false);
    }
  }

  if (!res.ok) {
    const text = await res.text();
    throw new Error(text || `${method} ${path} failed`);
  }
  return res.json();
}

function persistAuth() {
  localStorage.setItem("wmsAuth", JSON.stringify({ authToken, refreshToken, currentUser }));
}

function clearPersistedAuth() {
  localStorage.removeItem("wmsAuth");
}

function loadPersistedAuth() {
  const raw = localStorage.getItem("wmsAuth");
  if (!raw) {
    return;
  }
  try {
    const parsed = JSON.parse(raw);
    authToken = parsed.authToken || null;
    refreshToken = parsed.refreshToken || null;
    currentUser = parsed.currentUser || null;
  } catch {
    clearPersistedAuth();
  }
}

async function refreshAccessToken() {
  if (!refreshToken) {
    return false;
  }

  const res = await fetch(`${API_BASE}/auth/refresh`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ refresh_token: refreshToken }),
  });

  if (!res.ok) {
    authToken = null;
    refreshToken = null;
    currentUser = null;
    clearPersistedAuth();
    updateRoleUi();
    return false;
  }

  const body = await res.json();
  authToken = body.access_token;
  refreshToken = body.refresh_token;
  currentUser = { username: body.username, role: body.role };
  persistAuth();
  updateRoleUi();
  return true;
}

function renderInventory(rows) {
  inventoryBody.innerHTML = rows
    .map((row) => `<tr><td>${row.sku}</td><td>${row.quantity}</td><td>${row.location ?? ""}</td></tr>`)
    .join("");
}

function renderOrders(rows) {
  ordersBody.innerHTML = rows
    .map(
      (row) =>
        `<tr><td>${row.order_id}</td><td>${row.sku}</td><td>${row.quantity}</td><td>${row.status}</td></tr>`
    )
    .join("");
}

function renderQa(rows) {
  qaBody.innerHTML = rows
    .map((row) => {
      const statusClass = row.status === "PASS" ? "text-success" : "text-danger";
      return `<tr><td>${row.step}</td><td class="${statusClass}">${row.status}</td><td>${row.details}</td></tr>`;
    })
    .join("");
}

function renderAudit(rows) {
  auditBody.innerHTML = rows
    .map(
      (row) =>
        `<tr><td>${row.created_at ?? ""}</td><td>${row.actor_username ?? ""}</td><td>${row.actor_role ?? ""}</td><td>${row.action}</td><td>${row.status}</td><td>${row.target ?? ""}</td><td>${row.details ?? ""}</td><td>${row.ip_address ?? ""}</td></tr>`
    )
    .join("");
}

async function refreshData() {
  if (!canPerform("refresh")) {
    throw new Error("You must login before viewing data.");
  }
  clearMessage();
  const [inventory, orders] = await Promise.all([apiGet("/inventory"), apiGet("/orders")]);
  renderInventory(inventory);
  renderOrders(orders);
}

async function login() {
  const username = document.getElementById("username").value.trim();
  const password = document.getElementById("password").value;

  const res = await fetch(`${API_BASE}/auth/login`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ username, password }),
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(text || "Login failed");
  }

  const body = await res.json();
  authToken = body.access_token;
  refreshToken = body.refresh_token;
  currentUser = { username: body.username, role: body.role };
  persistAuth();
  updateRoleUi();
  showMessage(`Login successful. Role: ${body.role}`);
  await refreshData();
  if (body.role === "admin") {
    await loadAuditLogs();
  }
}

async function logout() {
  if (authToken) {
    await fetch(`${API_BASE}/auth/logout`, {
      method: "POST",
      headers: { Authorization: `Bearer ${authToken}` },
    });
  }
  authToken = null;
  refreshToken = null;
  currentUser = null;
  clearPersistedAuth();
  updateRoleUi();
  inventoryBody.innerHTML = "";
  ordersBody.innerHTML = "";
  auditBody.innerHTML = "";
  pickListCard.textContent = "No pick list loaded.";
  showMessage("Logged out.");
}

async function receiveShipment() {
  const sku = document.getElementById("receiveSku").value.trim();
  const quantity = Number(document.getElementById("receiveQty").value);
  const location = document.getElementById("receiveLoc").value.trim();
  await apiPost("/receive", { sku_name: sku, quantity, location_name: location });
  showMessage(`Received ${quantity} of ${sku} into ${location}.`);
  await refreshData();
}

async function createOrder() {
  const sku = document.getElementById("orderSku").value.trim();
  const quantity = Number(document.getElementById("orderQty").value);
  const created = await apiPost("/order", { sku_name: sku, quantity });
  document.getElementById("orderId").value = created.order_id;
  showMessage(`Created order #${created.order_id}.`);
  await refreshData();
}

async function viewPickList() {
  const orderId = Number(document.getElementById("orderId").value);
  const data = await apiGet(`/pick-list/${orderId}`);
  const lines = data.pick_lines
    .map((line) => `${line.quantity} x ${line.sku} from ${line.from_location || "Unassigned"}`)
    .join("<br>");
  pickListCard.innerHTML = `<strong>Order #${data.order_id}</strong><br>Status: ${data.status}<br>${lines}`;
}

async function pickOrder() {
  const orderId = Number(document.getElementById("orderId").value);
  await apiPost("/pick", { order_id: orderId });
  showMessage(`Order #${orderId} picked.`);
  await refreshData();
  await viewPickList();
}

async function shipOrder() {
  const orderId = Number(document.getElementById("orderId").value);
  await apiPost("/ship", { order_id: orderId });
  showMessage(`Order #${orderId} shipped.`);
  await refreshData();
  await viewPickList();
}

async function runQa() {
  if (!canPerform("runQa")) {
    throw new Error("Only admin can run QA automation from the UI.");
  }
  const rows = [];
  const add = (step, status, details) => rows.push({ step, status, details });

  try {
    await apiPost("/receive", { sku_name: "Widget-QA", quantity: 10, location_name: "B2" });
    add("Receive shipment", "PASS", "Widget-QA added to B2");
  } catch (err) {
    add("Receive shipment", "FAIL", err.message);
  }

  let orderId = null;
  try {
    const created = await apiPost("/order", { sku_name: "Widget-QA", quantity: 4 });
    orderId = created.order_id;
    add("Create order", "PASS", `Order #${orderId}`);
  } catch (err) {
    add("Create order", "FAIL", err.message);
  }

  if (orderId) {
    try {
      await apiGet(`/pick-list/${orderId}`);
      add("Generate pick list", "PASS", `Pick list for order #${orderId}`);
    } catch (err) {
      add("Generate pick list", "FAIL", err.message);
    }

    try {
      await apiPost("/pick", { order_id: orderId });
      add("Pick order", "PASS", `Order #${orderId} picked`);
    } catch (err) {
      add("Pick order", "FAIL", err.message);
    }

    try {
      await apiPost("/ship", { order_id: orderId });
      add("Ship order", "PASS", `Order #${orderId} shipped`);
    } catch (err) {
      add("Ship order", "FAIL", err.message);
    }
  }

  renderQa(rows);
  await refreshData();
}

async function loadAuditLogs() {
  if (!canPerform("viewAudit")) {
    throw new Error("Only admin can view audit logs.");
  }
  const limit = Number(document.getElementById("auditLimit").value) || 50;
  const rows = await apiGet(`/audit-logs?limit=${Math.max(1, Math.min(limit, 500))}`);
  renderAudit(rows);
  showMessage(`Loaded ${rows.length} audit log entries.`);
}

function bindEvents() {
  document.getElementById("refreshBtn").addEventListener("click", refreshData);
  document.getElementById("loginBtn").addEventListener("click", () => login().catch((e) => showMessage(e.message)));
  document.getElementById("logoutBtn").addEventListener("click", () => logout().catch((e) => showMessage(e.message)));
  document.getElementById("receiveBtn").addEventListener("click", () => receiveShipment().catch((e) => showMessage(e.message)));
  document.getElementById("createOrderBtn").addEventListener("click", () => createOrder().catch((e) => showMessage(e.message)));
  document.getElementById("pickListBtn").addEventListener("click", () => viewPickList().catch((e) => showMessage(e.message)));
  document.getElementById("pickBtn").addEventListener("click", () => pickOrder().catch((e) => showMessage(e.message)));
  document.getElementById("shipBtn").addEventListener("click", () => shipOrder().catch((e) => showMessage(e.message)));
  document.getElementById("runQaBtn").addEventListener("click", () => runQa().catch((e) => showMessage(e.message)));
  document.getElementById("loadAuditBtn").addEventListener("click", () => loadAuditLogs().catch((e) => showMessage(e.message)));
}

bindEvents();
loadPersistedAuth();
updateRoleUi();
if (authToken && currentUser) {
  refreshData().catch(async () => {
    const refreshed = await refreshAccessToken();
    if (refreshed) {
      await refreshData().catch((e) => showMessage(e.message));
    } else {
      showMessage("Session expired. Please login again.");
    }
  });
  if (currentUser.role === "admin") {
    loadAuditLogs().catch((e) => showMessage(e.message));
  }
}
