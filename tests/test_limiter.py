import asyncio
import pytest
from src.algorithms.base import LimiterConfig
from src.limiters.limiter import RateLimiterCoordinator

pytestmark = pytest.mark.asyncio

async def test_limiter_coordinator_crud(coordinator):
    limiter_id = "test-limiter-crud"
    config = LimiterConfig(
        algorithm="token-bucket",
        rate=10,
        window_size=60,
        burst=10
    )
    
    # Create
    await coordinator.create_limiter(limiter_id, config)
    
    # Read
    saved_config = await coordinator.get_limiter_config(limiter_id)
    assert saved_config is not None
    assert saved_config.algorithm == "token-bucket"
    assert saved_config.rate == 10
    
    # Check limit
    allowed, remaining, _ = await coordinator.check_limit(limiter_id, "client-1")
    assert allowed is True
    assert remaining == 9
    
    # Update config
    new_config = LimiterConfig(
        algorithm="token-bucket",
        rate=5,
        window_size=60,
        burst=5
    )
    await coordinator.create_limiter(limiter_id, new_config)
    saved_config = await coordinator.get_limiter_config(limiter_id)
    assert saved_config.rate == 5
    
    # Delete
    deleted = await coordinator.delete_limiter(limiter_id)
    assert deleted is True
    assert await coordinator.get_limiter_config(limiter_id) is None

async def test_limiter_stress(coordinator):
    limiter_id = "test-limiter-stress"
    # Use large window_size so refill rate is extremely small and won't drift during test execution
    config = LimiterConfig(
        algorithm="token-bucket",
        rate=1000,
        window_size=100000,
        burst=1000
    )
    await coordinator.create_limiter(limiter_id, config)
    
    # Concurrently execute 1050 checks
    async def task():
        allowed, _, _ = await coordinator.check_limit(limiter_id, "stress-client")
        return allowed
        
    tasks = [task() for _ in range(1050)]
    results = await asyncio.gather(*tasks)
    
    allowed_count = sum(1 for r in results if r)
    blocked_count = sum(1 for r in results if not r)
    
    assert allowed_count == 1000
    assert blocked_count == 50
