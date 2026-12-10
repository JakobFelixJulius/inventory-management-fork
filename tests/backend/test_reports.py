"""
Tests for reports API endpoints (quarterly performance and monthly trends).
"""
import pytest


QUARTERLY_URL = "/api/reports/quarterly"
MONTHLY_URL = "/api/reports/monthly-trends"


def get_orders(client, query=""):
    """Fetch raw orders with the same query string, for cross-checking."""
    response = client.get(f"/api/orders{query}")
    assert response.status_code == 200
    return response.json()


class TestQuarterlyReportEndpoints:
    """Test suite for /api/reports/quarterly."""

    def test_get_quarterly_reports(self, client):
        """Test getting quarterly reports without filters."""
        response = client.get(QUARTERLY_URL)
        assert response.status_code == 200

        data = response.json()
        assert isinstance(data, list)
        assert len(data) > 0

        first = data[0]
        for field in ["quarter", "total_orders", "total_revenue",
                      "delivered_orders", "avg_order_value", "fulfillment_rate"]:
            assert field in first

    def test_quarterly_report_types(self, client):
        """Test that quarterly report fields have correct types and ranges."""
        data = client.get(QUARTERLY_URL).json()

        for quarter in data:
            assert isinstance(quarter["total_orders"], int)
            assert isinstance(quarter["delivered_orders"], int)
            assert isinstance(quarter["total_revenue"], (int, float))
            assert isinstance(quarter["avg_order_value"], (int, float))
            assert isinstance(quarter["fulfillment_rate"], (int, float))
            assert quarter["total_orders"] > 0
            assert 0 <= quarter["delivered_orders"] <= quarter["total_orders"]
            assert 0 <= quarter["fulfillment_rate"] <= 100

    def test_quarterly_reports_sorted(self, client):
        """Test that quarters come back in chronological order."""
        quarters = [q["quarter"] for q in client.get(QUARTERLY_URL).json()]
        assert quarters == ["Q1-2025", "Q2-2025", "Q3-2025", "Q4-2025"]

    def test_quarterly_totals_match_orders(self, client):
        """Test that quarterly totals add up to the raw order data."""
        data = client.get(QUARTERLY_URL).json()
        all_orders = get_orders(client)

        assert sum(q["total_orders"] for q in data) == len(all_orders)
        expected_revenue = sum(o["total_value"] for o in all_orders)
        assert abs(sum(q["total_revenue"] for q in data) - expected_revenue) < 0.05

    def test_quarterly_average_and_fulfillment_calculation(self, client):
        """Test that avg order value and fulfillment rate are derived correctly."""
        for quarter in client.get(QUARTERLY_URL).json():
            expected_avg = quarter["total_revenue"] / quarter["total_orders"]
            assert abs(quarter["avg_order_value"] - expected_avg) < 0.01

            expected_rate = quarter["delivered_orders"] / quarter["total_orders"] * 100
            assert abs(quarter["fulfillment_rate"] - expected_rate) < 0.05

    def test_get_quarterly_reports_by_warehouse(self, client):
        """Test filtering quarterly reports by warehouse."""
        data = client.get(f"{QUARTERLY_URL}?warehouse=Tokyo").json()
        tokyo_orders = get_orders(client, "?warehouse=Tokyo")

        assert len(tokyo_orders) > 0
        assert sum(q["total_orders"] for q in data) == len(tokyo_orders)

    def test_get_quarterly_reports_by_category(self, client):
        """Test filtering quarterly reports by category (case-insensitive)."""
        data = client.get(f"{QUARTERLY_URL}?category=sensors").json()
        sensor_orders = get_orders(client, "?category=sensors")

        assert len(sensor_orders) > 0
        assert sum(q["total_orders"] for q in data) == len(sensor_orders)

    def test_get_quarterly_reports_by_status(self, client):
        """Test that a Delivered-only filter yields a 100% fulfillment rate."""
        data = client.get(f"{QUARTERLY_URL}?status=delivered").json()

        assert len(data) > 0
        for quarter in data:
            assert quarter["delivered_orders"] == quarter["total_orders"]
            assert quarter["fulfillment_rate"] == 100.0

    def test_get_quarterly_reports_by_month(self, client):
        """Test that a single-month filter leaves only that month's quarter."""
        data = client.get(f"{QUARTERLY_URL}?month=2025-05").json()
        may_orders = get_orders(client, "?month=2025-05")

        assert [q["quarter"] for q in data] == ["Q2-2025"]
        assert data[0]["total_orders"] == len(may_orders)

    def test_get_quarterly_reports_by_quarter(self, client):
        """Test filtering quarterly reports by a quarter value."""
        data = client.get(f"{QUARTERLY_URL}?month=Q3-2025").json()
        assert [q["quarter"] for q in data] == ["Q3-2025"]

    def test_get_quarterly_reports_multiple_filters(self, client):
        """Test combining all four filters."""
        query = "?warehouse=London&category=Controllers&status=Shipped&month=Q4-2025"
        data = client.get(f"{QUARTERLY_URL}{query}").json()
        matching_orders = get_orders(client, query)

        assert sum(q["total_orders"] for q in data) == len(matching_orders)

    def test_get_quarterly_reports_all_values_ignored(self, client):
        """Test that 'all' filter values behave like no filter."""
        unfiltered = client.get(QUARTERLY_URL).json()
        all_values = client.get(
            f"{QUARTERLY_URL}?warehouse=all&category=all&status=all&month=all"
        ).json()
        assert all_values == unfiltered

    def test_get_quarterly_reports_no_matches(self, client):
        """Test that a filter matching nothing returns an empty list."""
        response = client.get(f"{QUARTERLY_URL}?warehouse=Nowhere")
        assert response.status_code == 200
        assert response.json() == []


class TestMonthlyTrendEndpoints:
    """Test suite for /api/reports/monthly-trends."""

    def test_get_monthly_trends(self, client):
        """Test getting monthly trends without filters."""
        response = client.get(MONTHLY_URL)
        assert response.status_code == 200

        data = response.json()
        assert isinstance(data, list)
        assert len(data) == 12

        first = data[0]
        for field in ["month", "order_count", "revenue", "delivered_count"]:
            assert field in first

    def test_monthly_trend_types(self, client):
        """Test that monthly trend fields have correct types and formats."""
        for month in client.get(MONTHLY_URL).json():
            assert isinstance(month["order_count"], int)
            assert isinstance(month["delivered_count"], int)
            assert isinstance(month["revenue"], (int, float))
            assert len(month["month"]) == 7 and month["month"][4] == "-"
            assert 0 <= month["delivered_count"] <= month["order_count"]

    def test_monthly_trends_sorted(self, client):
        """Test that months come back in chronological order."""
        months = [m["month"] for m in client.get(MONTHLY_URL).json()]
        assert months == sorted(months)

    def test_monthly_revenue_rounded(self, client):
        """Test that revenue is rounded to cents (no float noise)."""
        for month in client.get(MONTHLY_URL).json():
            assert round(month["revenue"], 2) == month["revenue"]

    def test_get_monthly_trends_by_warehouse(self, client):
        """Test filtering monthly trends by warehouse."""
        data = client.get(f"{MONTHLY_URL}?warehouse=San Francisco").json()
        sf_orders = get_orders(client, "?warehouse=San Francisco")

        assert len(sf_orders) > 0
        assert sum(m["order_count"] for m in data) == len(sf_orders)

    def test_get_monthly_trends_by_month(self, client):
        """Test that a month filter returns only that month."""
        data = client.get(f"{MONTHLY_URL}?month=2025-03").json()
        assert [m["month"] for m in data] == ["2025-03"]

    def test_get_monthly_trends_by_quarter(self, client):
        """Test that a quarter filter returns its three months."""
        data = client.get(f"{MONTHLY_URL}?month=Q1-2025").json()
        assert [m["month"] for m in data] == ["2025-01", "2025-02", "2025-03"]

    def test_get_monthly_trends_multiple_filters(self, client):
        """Test combining filters; totals must match the raw orders."""
        query = "?warehouse=Tokyo&category=Sensors&status=Delivered"
        data = client.get(f"{MONTHLY_URL}{query}").json()
        matching_orders = get_orders(client, query)

        assert sum(m["order_count"] for m in data) == len(matching_orders)
        for month in data:
            assert month["delivered_count"] == month["order_count"]

    def test_monthly_and_quarterly_totals_agree(self, client):
        """Test that both report endpoints agree on totals under the same filter."""
        query = "?category=Actuators"
        quarterly = client.get(f"{QUARTERLY_URL}{query}").json()
        monthly = client.get(f"{MONTHLY_URL}{query}").json()

        assert sum(q["total_orders"] for q in quarterly) == sum(m["order_count"] for m in monthly)
        assert abs(sum(q["total_revenue"] for q in quarterly)
                   - sum(m["revenue"] for m in monthly)) < 0.05

    def test_get_monthly_trends_no_matches(self, client):
        """Test that a filter matching nothing returns an empty list."""
        response = client.get(f"{MONTHLY_URL}?month=2026-01")
        assert response.status_code == 200
        assert response.json() == []
