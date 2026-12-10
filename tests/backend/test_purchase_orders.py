"""
Tests for purchase order API endpoints and the purchase order fields on backlog items.
"""
import pytest

import mock_data


@pytest.fixture(autouse=True)
def restore_purchase_orders():
    """Restore the in-memory purchase order list after each test.

    The list is loaded from purchase_orders.json, so it is snapshotted and
    put back rather than cleared, keeping any seeded data intact.
    """
    original = list(mock_data.purchase_orders)
    yield
    mock_data.purchase_orders[:] = original


def first_backlog_item(client):
    """Return a backlog item that has no purchase order yet."""
    items = client.get("/api/backlog").json()
    item = next(i for i in items if not i["has_purchase_order"])
    return item


def po_payload(backlog_item_id, **overrides):
    """Build a valid purchase order request body."""
    payload = {
        "backlog_item_id": backlog_item_id,
        "supplier_name": "FilterMax Inc",
        "quantity": 350,
        "unit_cost": 6.4,
        "expected_delivery_date": "2026-12-24",
        "notes": "Rush order",
    }
    payload.update(overrides)
    return payload


class TestPurchaseOrderEndpoints:
    """Test suite for purchase order endpoints."""

    def test_create_purchase_order(self, client):
        """Test raising a purchase order for a backlog item."""
        item = first_backlog_item(client)

        response = client.post("/api/purchase-orders", json=po_payload(item["id"]))
        assert response.status_code == 201

        po = response.json()
        assert po["backlog_item_id"] == item["id"]
        assert po["supplier_name"] == "FilterMax Inc"
        assert po["quantity"] == 350
        assert po["unit_cost"] == 6.4
        assert po["expected_delivery_date"] == "2026-12-24"
        assert po["status"] == "Pending"
        assert po["id"].startswith("PO-")
        assert "T" in po["created_date"]

    def test_get_purchase_order_by_backlog_item(self, client):
        """Test fetching a purchase order by its backlog item."""
        item = first_backlog_item(client)
        created = client.post("/api/purchase-orders", json=po_payload(item["id"])).json()

        response = client.get(f"/api/purchase-orders/{item['id']}")
        assert response.status_code == 200
        assert response.json() == created

    def test_get_nonexistent_purchase_order(self, client):
        """Test that a backlog item without a purchase order returns 404."""
        item = first_backlog_item(client)
        response = client.get(f"/api/purchase-orders/{item['id']}")
        assert response.status_code == 404
        assert "detail" in response.json()

    def test_backlog_reflects_purchase_order(self, client):
        """Test that the backlog item reports its purchase order once one exists."""
        item = first_backlog_item(client)
        assert item["purchase_order_id"] is None

        po = client.post("/api/purchase-orders", json=po_payload(item["id"])).json()

        updated = next(i for i in client.get("/api/backlog").json() if i["id"] == item["id"])
        assert updated["has_purchase_order"] is True
        assert updated["purchase_order_id"] == po["id"]

    def test_create_purchase_order_unknown_backlog_item(self, client):
        """Test that an unknown backlog item is rejected."""
        response = client.post("/api/purchase-orders", json=po_payload("nonexistent-999"))
        assert response.status_code == 404
        assert "not found" in response.json()["detail"].lower()

    def test_create_duplicate_purchase_order(self, client):
        """Test that a backlog item can have only one purchase order."""
        item = first_backlog_item(client)
        client.post("/api/purchase-orders", json=po_payload(item["id"]))

        response = client.post("/api/purchase-orders", json=po_payload(item["id"]))
        assert response.status_code == 409
        matching = [po for po in mock_data.purchase_orders if po["backlog_item_id"] == item["id"]]
        assert len(matching) == 1

    @pytest.mark.parametrize(
        "overrides",
        [
            {"quantity": 0},
            {"quantity": -5},
            {"unit_cost": -1},
            {"supplier_name": ""},
            {"expected_delivery_date": "24/12/2026"},
        ],
    )
    def test_create_purchase_order_invalid(self, client, overrides):
        """Test that invalid purchase order payloads are rejected."""
        item = first_backlog_item(client)
        response = client.post("/api/purchase-orders", json=po_payload(item["id"], **overrides))
        assert response.status_code == 422
