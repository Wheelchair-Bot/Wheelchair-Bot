"""Tests for the main API endpoints."""

import httpx
import pytest
import pytest_asyncio
from wheelchair_bot.main import app

pytestmark = pytest.mark.asyncio


@pytest_asyncio.fixture
async def client():
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as connection:
        yield connection


async def test_root(client):
    """Test root endpoint."""
    response = await client.get("/")
    assert response.status_code == 200
    data = response.json()
    assert data["name"] == "Wheelchair Bot API"
    assert data["status"] == "running"
    assert "version" in data


async def test_health_check(client):
    """Test health check endpoint."""
    response = await client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "healthy"}


async def test_get_status(client):
    """Test status endpoint."""
    response = await client.get("/api/status")
    assert response.status_code == 200
    data = response.json()
    assert "battery_level" in data
    assert "is_moving" in data
    assert "speed" in data
    assert "direction" in data


async def test_move_valid(client):
    """Test move endpoint with valid parameters."""
    response = await client.post("/api/move?direction=forward&speed=50")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert data["command"] == "forward"
    assert data["speed"] == 50


async def test_move_invalid_direction(client):
    """Test move endpoint with invalid direction."""
    response = await client.post("/api/move?direction=invalid&speed=50")
    assert response.status_code == 200
    data = response.json()
    assert "error" in data


async def test_move_invalid_speed(client):
    """Test move endpoint with invalid speed."""
    response = await client.post("/api/move?direction=forward&speed=150")
    assert response.status_code == 200
    data = response.json()
    assert "error" in data
