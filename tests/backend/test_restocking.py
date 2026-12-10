"""
Tests for restocking API endpoints and the demand forecast pricing fields they rely on.
"""
from datetime import datetime, timedelta

import pytest

import mock_data


@pytest.fixture(autouse=True)
def clear_restocking_orders():
    """Empty the in-memory restocking order list around each test.

    main.py imports the same list object from mock_data, so clearing it
    in place resets the server state without reloading the app.
    """
    mock_data.restocking_orders.clear()
    yield
    mock_data.restocking_orders.clear()


def forecast_by_sku(client):
    """Return demand forecasts keyed by SKU."""
    return {f["item_sku"]: f for f in client.get("/api/demand").json()}


class TestDemandPricingFields:
    """Test suite for the pricing fields on demand forecasts."""

    def test_demand_has_unit_cost_and_lead_time(self, client):
        """Test that every forecast has a positive unit cost and lead time."""
        response = client.get("/api/demand")
        assert response.status_code == 200

        data = response.json()
        assert len(data) > 0
        for forecast in data:
            assert isinstance(forecast["unit_cost"], (int, float))
            assert isinstance(forecast["lead_time_days"], int)
            assert forecast["unit_cost"] > 0
            assert forecast["lead_time_days"] > 0


class TestRestockingOrderEndpoints:
    """Test suite for restocking order endpoints."""

    def test_get_restocking_orders_empty(self, client):
        """Test that no restocking orders exist before any are submitted."""
        response = client.get("/api/restocking-orders")
        assert response.status_code == 200
        assert response.json() == []

    def test_create_restocking_order(self, client):
        """Test submitting a valid restocking order."""
        forecasts = forecast_by_sku(client)
        widget, controller = forecasts["WDG-001"], forecasts["CTL-330"]
        payload = {
            "budget": 10000,
            "items": [
                {"sku": "WDG-001", "name": widget["item_name"], "quantity": 10, "unit_cost": widget["unit_cost"]},
                {"sku": "CTL-330", "name": controller["item_name"], "quantity": 1, "unit_cost": controller["unit_cost"]},
            ],
        }

        response = client.post("/api/restocking-orders", json=payload)
        assert response.status_code == 201

        order = response.json()
        assert order["status"] == "Submitted"
        assert order["order_number"].startswith("RST-")
        assert order["budget"] == 10000
        assert len(order["items"]) == 2

        expected_total = 10 * widget["unit_cost"] + 1 * controller["unit_cost"]
        assert abs(order["total_cost"] - expected_total) < 0.01

    def test_restocking_order_lead_time_is_longest_item(self, client):
        """Test that the order lead time is the longest item lead time."""
        forecasts = forecast_by_sku(client)
        skus = ["WDG-001", "CTL-330", "FLT-405"]
        payload = {
            "budget": 10000,
            "items": [
                {"sku": s, "name": forecasts[s]["item_name"], "quantity": 1, "unit_cost": forecasts[s]["unit_cost"]}
                for s in skus
            ],
        }

        order = client.post("/api/restocking-orders", json=payload).json()

        expected_lead_time = max(forecasts[s]["lead_time_days"] for s in skus)
        assert order["lead_time_days"] == expected_lead_time

        submitted = datetime.fromisoformat(order["submitted_date"])
        expected_delivery = datetime.fromisoformat(order["expected_delivery"])
        assert expected_delivery - submitted == timedelta(days=expected_lead_time)

    def test_restocking_order_uses_server_prices(self, client):
        """Test that the total uses server prices, not the client-sent unit cost."""
        widget = forecast_by_sku(client)["WDG-001"]
        payload = {
            "budget": 10000,
            "items": [{"sku": "WDG-001", "name": "x", "quantity": 4, "unit_cost": 0.01}],
        }

        order = client.post("/api/restocking-orders", json=payload).json()

        assert abs(order["total_cost"] - 4 * widget["unit_cost"]) < 0.01
        assert order["items"][0]["unit_cost"] == widget["unit_cost"]

    def test_get_restocking_orders_newest_first(self, client):
        """Test that submitted orders are listed newest first."""
        item = {"sku": "WDG-001", "name": "Widget", "quantity": 1, "unit_cost": 12.5}
        first = client.post("/api/restocking-orders", json={"budget": 100, "items": [item]}).json()
        second = client.post("/api/restocking-orders", json={"budget": 100, "items": [item]}).json()

        response = client.get("/api/restocking-orders")
        assert response.status_code == 200

        data = response.json()
        assert [o["order_number"] for o in data] == [second["order_number"], first["order_number"]]

    def test_create_restocking_order_unknown_sku(self, client):
        """Test that an unknown SKU is rejected."""
        payload = {
            "budget": 1000,
            "items": [{"sku": "NOPE-999", "name": "Ghost", "quantity": 1, "unit_cost": 1}],
        }
        response = client.post("/api/restocking-orders", json=payload)
        assert response.status_code == 400
        assert "NOPE-999" in response.json()["detail"]

    def test_create_restocking_order_over_budget(self, client):
        """Test that an order costing more than the budget is rejected."""
        payload = {
            "budget": 100,
            "items": [{"sku": "CTL-330", "name": "Controller", "quantity": 1, "unit_cost": 240}],
        }
        response = client.post("/api/restocking-orders", json=payload)
        assert response.status_code == 400
        assert "budget" in response.json()["detail"].lower()
        assert client.get("/api/restocking-orders").json() == []

    def test_create_restocking_order_duplicate_sku(self, client):
        """Test that the same SKU on two lines is rejected."""
        item = {"sku": "WDG-001", "name": "Widget", "quantity": 1, "unit_cost": 12.5}
        response = client.post("/api/restocking-orders", json={"budget": 1000, "items": [item, item]})
        assert response.status_code == 400
        assert client.get("/api/restocking-orders").json() == []

    def test_create_restocking_order_empty_items(self, client):
        """Test that an order with no items is rejected."""
        response = client.post("/api/restocking-orders", json={"budget": 1000, "items": []})
        assert response.status_code == 422

    @pytest.mark.parametrize("quantity", [0, -5])
    def test_create_restocking_order_invalid_quantity(self, client, quantity):
        """Test that zero or negative quantities are rejected."""
        payload = {
            "budget": 1000,
            "items": [{"sku": "WDG-001", "name": "Widget", "quantity": quantity, "unit_cost": 12.5}],
        }
        response = client.post("/api/restocking-orders", json=payload)
        assert response.status_code == 422
