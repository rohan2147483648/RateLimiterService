import pytest
from src.cache.memory_cache import MemoryCache
from src.cache.manager import CacheManager
from src.limiters.limiter import RateLimiterCoordinator

@pytest.fixture
async def memory_cache():
    cache = MemoryCache()
    await cache.connect()
    yield cache
    await cache.close()

@pytest.fixture
async def cache_manager():
    # Force memory fallback for unit tests by passing a dummy redis url
    manager = CacheManager(redis_url="redis://localhost:9999", allow_fallback=True)
    await manager.connect()
    yield manager
    await manager.close()

@pytest.fixture
async def coordinator(cache_manager):
    return RateLimiterCoordinator(cache_manager)
