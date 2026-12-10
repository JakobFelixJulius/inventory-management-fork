"""
Tests for task API endpoints.
"""
import pytest

import mock_data


@pytest.fixture(autouse=True)
def clear_tasks():
    """Empty the in-memory task list around each test.

    main.py imports the same list object from mock_data, so clearing it
    in place resets the server state without reloading the app.
    """
    mock_data.tasks.clear()
    yield
    mock_data.tasks.clear()


def new_task(client, title="Check Q4 stock", priority="high", due="2026-12-24"):
    """Create a task through the API and return the response."""
    return client.post("/api/tasks", json={"title": title, "priority": priority, "dueDate": due})


class TestTaskEndpoints:
    """Test suite for task endpoints."""

    def test_get_tasks_empty(self, client):
        """Test that no tasks exist before any are created."""
        response = client.get("/api/tasks")
        assert response.status_code == 200
        assert response.json() == []

    def test_create_task(self, client):
        """Test creating a task."""
        response = new_task(client, title="  Approve Tokyo orders  ")
        assert response.status_code == 201

        task = response.json()
        assert task["title"] == "Approve Tokyo orders"
        assert task["priority"] == "high"
        assert task["dueDate"] == "2026-12-24"
        assert task["status"] == "pending"
        # String IDs keep API tasks apart from the client's numeric sample tasks
        assert isinstance(task["id"], str)

    def test_get_tasks_newest_first(self, client):
        """Test that tasks are listed newest first."""
        first = new_task(client, title="First").json()
        second = new_task(client, title="Second").json()

        data = client.get("/api/tasks").json()
        assert [t["id"] for t in data] == [second["id"], first["id"]]

    def test_toggle_task(self, client):
        """Test that PATCH toggles a task between pending and completed."""
        task = new_task(client).json()

        response = client.patch(f"/api/tasks/{task['id']}")
        assert response.status_code == 200
        assert response.json()["status"] == "completed"

        response = client.patch(f"/api/tasks/{task['id']}")
        assert response.json()["status"] == "pending"

    def test_delete_task(self, client):
        """Test deleting a task."""
        task = new_task(client).json()

        response = client.delete(f"/api/tasks/{task['id']}")
        assert response.status_code == 200
        assert response.json()["id"] == task["id"]
        assert client.get("/api/tasks").json() == []

    def test_task_ids_not_reused_after_delete(self, client):
        """Test that a new task never gets the ID of a deleted one."""
        first = new_task(client, title="First").json()
        second = new_task(client, title="Second").json()
        client.delete(f"/api/tasks/{first['id']}")

        third = new_task(client, title="Third").json()
        assert third["id"] not in (first["id"], second["id"])

    @pytest.mark.parametrize("method", ["patch", "delete"])
    def test_nonexistent_task(self, client, method):
        """Test that toggling or deleting an unknown task returns 404."""
        response = getattr(client, method)("/api/tasks/task-999")
        assert response.status_code == 404
        assert "not found" in response.json()["detail"].lower()

    def test_create_task_blank_title(self, client):
        """Test that a whitespace-only title is rejected."""
        response = new_task(client, title="   ")
        assert response.status_code == 400
        assert client.get("/api/tasks").json() == []

    @pytest.mark.parametrize(
        "payload",
        [
            {"title": "", "priority": "high", "dueDate": "2026-12-24"},
            {"title": "x", "priority": "urgent", "dueDate": "2026-12-24"},
            {"title": "x", "priority": "high", "dueDate": "not-a-date"},
            {"title": "x", "priority": "high"},
        ],
    )
    def test_create_task_invalid(self, client, payload):
        """Test that invalid task payloads are rejected."""
        response = client.post("/api/tasks", json=payload)
        assert response.status_code == 422
