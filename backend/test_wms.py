import os
from typing import Any, Dict, List

import requests


BASE = os.getenv("WMS_API_BASE", "http://localhost:8002")


def _login(username: str, password: str) -> Dict[str, str]:
    response = requests.post(
        f"{BASE}/auth/login",
        json={"username": username, "password": password},
        timeout=15,
    )
    if response.status_code != 200:
        raise RuntimeError(f"Login failed for {username}: {response.text}")
    data = response.json()
    return {"access_token": data["access_token"], "refresh_token": data["refresh_token"]}


def _assert_ok(response: requests.Response, step_name: str) -> Dict[str, Any]:
    passed = response.status_code == 200
    return {
        "step": step_name,
        "status": "PASS" if passed else "FAIL",
        "http_status": response.status_code,
        "details": response.json() if response.headers.get("content-type", "").startswith("application/json") else response.text,
    }


def run_e2e() -> List[Dict[str, Any]]:
    report: List[Dict[str, Any]] = []
    receiver_tokens = _login("receiver", "receiver123")
    picker_tokens = _login("picker", "picker123")
    shipper_tokens = _login("shipper", "shipper123")

    receiver_headers = {"Authorization": f"Bearer {receiver_tokens['access_token']}"}
    picker_headers = {"Authorization": f"Bearer {picker_tokens['access_token']}"}
    shipper_headers = {"Authorization": f"Bearer {shipper_tokens['access_token']}"}

    refresh = requests.post(
        f"{BASE}/auth/refresh",
        json={"refresh_token": receiver_tokens["refresh_token"]},
        timeout=15,
    )
    report.append(_assert_ok(refresh, "refresh receiver token"))
    if refresh.status_code == 200:
        refreshed_access = refresh.json()["access_token"]
        receiver_headers = {"Authorization": f"Bearer {refreshed_access}"}

    receive = requests.post(
        f"{BASE}/receive",
        params={"sku_name": "Widget-E2E", "quantity": 10, "location_name": "A1"},
        headers=receiver_headers,
        timeout=15,
    )
    report.append(_assert_ok(receive, "receive shipment"))
    if receive.status_code != 200:
        return report

    unauthorized_receive = requests.post(
        f"{BASE}/receive",
        params={"sku_name": "Widget-E2E", "quantity": 1, "location_name": "A2"},
        headers=picker_headers,
        timeout=15,
    )
    report.append(
        {
            "step": "role check - picker cannot receive",
            "status": "PASS" if unauthorized_receive.status_code == 403 else "FAIL",
            "http_status": unauthorized_receive.status_code,
            "details": unauthorized_receive.text,
        }
    )

    order = requests.post(
        f"{BASE}/order",
        params={"sku_name": "Widget-E2E", "quantity": 5},
        headers=receiver_headers,
        timeout=15,
    )
    report.append(_assert_ok(order, "create order"))
    if order.status_code != 200:
        return report

    order_id = order.json()["order_id"]

    pick_list = requests.get(f"{BASE}/pick-list/{order_id}", headers=picker_headers, timeout=15)
    report.append(_assert_ok(pick_list, "get pick list"))
    if pick_list.status_code != 200:
        return report

    pick = requests.post(f"{BASE}/pick", params={"order_id": order_id}, headers=picker_headers, timeout=15)
    report.append(_assert_ok(pick, "pick order"))
    if pick.status_code != 200:
        return report

    ship = requests.post(f"{BASE}/ship", params={"order_id": order_id}, headers=shipper_headers, timeout=15)
    report.append(_assert_ok(ship, "ship order"))

    return report


def test_receive_pick_ship_flow() -> None:
    report = run_e2e()
    failed = [row for row in report if row["status"] == "FAIL"]
    assert not failed, f"E2E failures: {failed}"


if __name__ == "__main__":
    rows = run_e2e()
    for row in rows:
        print(f"{row['status']}: {row['step']} (HTTP {row['http_status']})")
