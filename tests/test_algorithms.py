import asyncio
import time
import pytest
from src.algorithms.base import LimiterConfig
from src.algorithms.token_bucket import TokenBucketAlgorithm
from src.algorithms.sliding_window import SlidingWindowLogAlgorithm
from src.algorithms.leaky_bucket import LeakyBucketAlgorithm

pytestmark = pytest.mark.asyncio

async def test_token_bucket(memory_cache):
    algo = TokenBucketAlgorithm(memory_cache)
    config = LimiterConfig(
        algorithm="token-bucket",
        rate=5,
        window_size=1,
        burst=5
    )
    
    # 1. Consume 5 tokens
    for i in range(5):
        allowed, remaining, _ = await algo.is_allowed("test-tb", config, cost=1)
        assert allowed is True
        assert remaining == 5 - (i + 1)
        
    # 2. 6th token should be blocked
    allowed, remaining, _ = await algo.is_allowed("test-tb", config, cost=1)
    assert allowed is False
    assert remaining == 0
    
    # 3. Wait for refill (refill rate is 5 tokens per second)
    await asyncio.sleep(0.4)
    # Refilled around 2 tokens
    allowed, remaining, _ = await algo.is_allowed("test-tb", config, cost=1)
    assert allowed is True
    assert remaining >= 1

async def test_sliding_window_log(memory_cache):
    algo = SlidingWindowLogAlgorithm(memory_cache)
    config = LimiterConfig(
        algorithm="sliding-window",
        rate=3,
        window_size=1,
        burst=3
    )
    
    # Consume 3 requests
    for i in range(3):
        allowed, remaining, _ = await algo.is_allowed("test-sw", config, cost=1)
        assert allowed is True
        assert remaining == 3 - (i + 1)
        
    # 4th request should be blocked
    allowed, remaining, _ = await algo.is_allowed("test-sw", config, cost=1)
    assert allowed is False
    
    # Wait for oldest request to slide out
    await asyncio.sleep(1.1)
    allowed, remaining, _ = await algo.is_allowed("test-sw", config, cost=1)
    assert allowed is True
    assert remaining == 2

async def test_leaky_bucket(memory_cache):
    algo = LeakyBucketAlgorithm(memory_cache)
    config = LimiterConfig(
        algorithm="leaky-bucket",
        rate=2,
        window_size=1,
        burst=2
    )
    
    # Fill the bucket (capacity = 2, leak rate = 2/sec)
    allowed, remaining, _ = await algo.is_allowed("test-lb", config, cost=1)
    assert allowed is True
    
    allowed, remaining, _ = await algo.is_allowed("test-lb", config, cost=1)
    assert allowed is True
    assert remaining == 0
    
    # 3rd request overflows
    allowed, remaining, _ = await algo.is_allowed("test-lb", config, cost=1)
    assert allowed is False
    
    # Wait for leak
    await asyncio.sleep(0.5) # Leaks 1 request (0.5 * 2)
    allowed, remaining, _ = await algo.is_allowed("test-lb", config, cost=1)
    assert allowed is True
