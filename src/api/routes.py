from fastapi import APIRouter, Depends, HTTPException, Response, status
from typing import Annotated

from src.algorithms.base import LimiterConfig
from src.api.models import (
    CheckLimitRequest,
    CheckLimitResponse,
    CreateLimiterRequest,
    CreateLimiterResponse,
    DeleteLimiterResponse,
    HealthResponse,
    LimiterStatusResponse,
    UpdateLimiterConfigResponse,
)
from src.limiters.limiter import RateLimiterCoordinator

router = APIRouter(prefix="", tags=["Rate Limiting"])

# Global coordinator reference, to be set on app startup
_coordinator: Annotated[RateLimiterCoordinator | None, None] = None

def get_coordinator() -> RateLimiterCoordinator:
    if _coordinator is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Rate limiting coordinator is not initialized."
        )
    return _coordinator

@router.post("/limiter/create", response_model=CreateLimiterResponse, status_code=status.HTTP_201_CREATED)
async def create_limiter(
    request: CreateLimiterRequest,
    coordinator: RateLimiterCoordinator = Depends(get_coordinator)
):
    await coordinator.create_limiter(request.id, request.config)
    return CreateLimiterResponse(id=request.id, config=request.config)

@router.post("/limiter/{limiter_id}/check", response_model=CheckLimitResponse)
async def check_limit(
    limiter_id: str,
    request: CheckLimitRequest,
    response: Response,
    coordinator: RateLimiterCoordinator = Depends(get_coordinator)
):
    try:
        allowed, remaining, reset_time = await coordinator.check_limit(
            limiter_id, request.client_key, request.cost
        )
        config = await coordinator.get_limiter_config(limiter_id)
        
        # Add rate limit headers
        if config:
            response.headers["X-RateLimit-Limit"] = str(config.rate)
        response.headers["X-RateLimit-Remaining"] = str(remaining)
        response.headers["X-RateLimit-Reset"] = str(round(reset_time, 2))
        
        if not allowed:
            # Although we reject, API returns 200 OK with allowed=false, 
            # or could throw 429 Too Many Requests. Let's return 200 OK but headers set,
            # and optionally we can set status code to 429 or keep 200 per request description.
            # Usually `/check` endpoints return 200/204 or 429.
            # Let's keep status code 200 but allowed=false, or we can set status to 429.
            # To be flexible, returning CheckLimitResponse is 200, which has allowed: bool.
            # Let's also support status code 429 if rate limit exceeded by changing response.status_code if desired,
            # or just return allowed: False. Returning 200 with allowed: False is cleaner for Check endpoint.
            pass
            
        return CheckLimitResponse(allowed=allowed, remaining=remaining, reset_time=reset_time)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))

@router.get("/limiter/{limiter_id}/status", response_model=LimiterStatusResponse)
async def get_status(
    limiter_id: str,
    coordinator: RateLimiterCoordinator = Depends(get_coordinator)
):
    config = await coordinator.get_limiter_config(limiter_id)
    if not config:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Rate limiter with ID '{limiter_id}' does not exist."
        )
    return LimiterStatusResponse(id=limiter_id, config=config)

@router.put("/limiter/{limiter_id}/config", response_model=UpdateLimiterConfigResponse)
async def update_config(
    limiter_id: str,
    config: LimiterConfig,
    coordinator: RateLimiterCoordinator = Depends(get_coordinator)
):
    existing = await coordinator.get_limiter_config(limiter_id)
    if not existing:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Rate limiter with ID '{limiter_id}' does not exist."
        )
    await coordinator.create_limiter(limiter_id, config)
    return UpdateLimiterConfigResponse(id=limiter_id, config=config)

@router.delete("/limiter/{limiter_id}", response_model=DeleteLimiterResponse)
async def delete_limiter(
    limiter_id: str,
    coordinator: RateLimiterCoordinator = Depends(get_coordinator)
):
    deleted = await coordinator.delete_limiter(limiter_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Rate limiter with ID '{limiter_id}' does not exist."
        )
    return DeleteLimiterResponse(id=limiter_id)

@router.get("/health", response_model=HealthResponse)
async def health(
    coordinator: RateLimiterCoordinator = Depends(get_coordinator)
):
    connected = await coordinator.cache.is_connected()
    return HealthResponse(
        status="healthy" if connected else "degraded",
        cache_connected=connected
    )
