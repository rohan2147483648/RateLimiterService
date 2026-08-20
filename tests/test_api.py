import pytest
import httpx
from src.main import app, lifespan

pytestmark = pytest.mark.asyncio

@pytest.fixture
async def client():
    async with lifespan(app):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://testserver") as cl:
            yield cl

async def test_api_workflow(client):
    # 1. Health check
    health_resp = await client.get("/health")
    assert health_resp.status_code == 200
    assert health_resp.json()["status"] in ("healthy", "degraded")
    
    limiter_id = "api-test-limiter"
    config_payload = {
        "algorithm": "token-bucket",
        "rate": 3,
        "window_size": 10,
        "burst": 3
    }
    
    # 2. Create limiter
    create_resp = await client.post(
        "/limiter/create",
        json={"id": limiter_id, "config": config_payload}
    )
    assert create_resp.status_code == 201
    assert create_resp.json()["id"] == limiter_id
    
    # 3. Status check
    status_resp = await client.get(f"/limiter/{limiter_id}/status")
    assert status_resp.status_code == 200
    assert status_resp.json()["config"]["algorithm"] == "token-bucket"
    
    # 4. Check limits
    for i in range(3):
        check_resp = await client.post(
            f"/limiter/{limiter_id}/check",
            json={"client_key": "user-1", "cost": 1}
        )
        assert check_resp.status_code == 200
        assert check_resp.json()["allowed"] is True
        assert check_resp.json()["remaining"] == 3 - (i + 1)
        # Verify custom response headers
        assert "X-RateLimit-Limit" in check_resp.headers
        assert "X-RateLimit-Remaining" in check_resp.headers
        assert "X-RateLimit-Reset" in check_resp.headers
        
    # 5. Breach limit
    breach_resp = await client.post(
        f"/limiter/{limiter_id}/check",
        json={"client_key": "user-1", "cost": 1}
    )
    assert breach_resp.status_code == 200
    assert breach_resp.json()["allowed"] is False
    assert breach_resp.headers["X-RateLimit-Remaining"] == "0"
    
    # 6. Put config update
    config_payload["rate"] = 5
    config_payload["burst"] = 5
    update_resp = await client.put(
        f"/limiter/{limiter_id}/config",
        json=config_payload
    )
    assert update_resp.status_code == 200
    assert update_resp.json()["config"]["rate"] == 5
    
    # 7. Delete limiter
    del_resp = await client.delete(f"/limiter/{limiter_id}")
    assert del_resp.status_code == 200
    assert del_resp.json()["id"] == limiter_id
    
    # 8. Check deleted status
    status_deleted_resp = await client.get(f"/limiter/{limiter_id}/status")
    assert status_deleted_resp.status_code == 404
