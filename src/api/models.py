from pydantic import BaseModel, Field
from src.algorithms.base import LimiterConfig

class CreateLimiterRequest(BaseModel):
    id: str = Field(..., description="Unique ID for the rate limiter")
    config: LimiterConfig

class CreateLimiterResponse(BaseModel):
    status: str = "created"
    id: str
    config: LimiterConfig

class CheckLimitRequest(BaseModel):
    client_key: str = Field(..., description="Unique client identifier (e.g. IP or user ID)")
    cost: int = Field(1, ge=1, description="Cost of the request")

class CheckLimitResponse(BaseModel):
    allowed: bool
    remaining: int
    reset_time: float

class LimiterStatusResponse(BaseModel):
    id: str
    config: LimiterConfig

class UpdateLimiterConfigResponse(BaseModel):
    status: str = "updated"
    id: str
    config: LimiterConfig

class DeleteLimiterResponse(BaseModel):
    status: str = "deleted"
    id: str

class HealthResponse(BaseModel):
    status: str
    cache_connected: bool
