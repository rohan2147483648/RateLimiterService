from contextlib import asynccontextmanager
from fastapi import FastAPI
from src.config import settings
from src.cache.manager import CacheManager
from src.limiters.limiter import RateLimiterCoordinator
from src.api import routes
from src.logger import logger

# Global cache and coordinator instances
cache_manager: CacheManager | None = None

@asynccontextmanager
async def lifespan(app: FastAPI):
    global cache_manager
    logger.info("Initializing Rate Limiting Service...")
    
    # Initialize cache manager with fallback support
    cache_manager = CacheManager(
        redis_url=settings.REDIS_URL,
        allow_fallback=settings.ALLOW_MEMORY_FALLBACK
    )
    await cache_manager.connect()
    
    # Initialize coordinator
    coordinator = RateLimiterCoordinator(cache_manager)
    
    # Expose coordinator to routes module
    routes._coordinator = coordinator
    
    yield
    
    # Shutdown cache connections
    if cache_manager:
        logger.info("Closing cache connections...")
        await cache_manager.close()

app = FastAPI(
    title="Rate Limiting Service",
    description="Production-grade distributed rate limiting service with fallback.",
    version="1.0.0",
    lifespan=lifespan
)

app.include_router(routes.router)
