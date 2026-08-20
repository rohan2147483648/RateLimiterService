from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional

class BaseCache(ABC):
    """Abstract Base Class for Cache Backends."""
    
    @abstractmethod
    async def connect(self) -> None:
        """Establish connection to the cache."""
        pass
        
    @abstractmethod
    async def close(self) -> None:
        """Close cache connection."""
        pass

    @abstractmethod
    async def is_connected(self) -> bool:
        """Check if cache connection is active."""
        pass

    @abstractmethod
    async def get(self, key: str) -> Optional[str]:
        """Get value for a key."""
        pass

    @abstractmethod
    async def set(self, key: str, value: str, expire: Optional[int] = None) -> None:
        """Set value for a key with optional TTL in seconds."""
        pass

    @abstractmethod
    async def delete(self, key: str) -> None:
        """Delete a key."""
        pass

    @abstractmethod
    async def hgetall(self, key: str) -> Dict[str, str]:
        """Get all fields and values of a hash."""
        pass

    @abstractmethod
    async def hset(self, key: str, mapping: Dict[str, Any], expire: Optional[int] = None) -> None:
        """Set multiple hash fields. Optionally set key expiration."""
        pass

    # Sorted Set Operations (used for Sliding Window Log)
    @abstractmethod
    async def zadd(self, key: str, mapping: Dict[str, float], expire: Optional[int] = None) -> None:
        """Add members to a sorted set with scores."""
        pass

    @abstractmethod
    async def zremrangebyscore(self, key: str, min_score: float, max_score: float) -> int:
        """Remove members in a sorted set with scores in range."""
        pass

    @abstractmethod
    async def zcard(self, key: str) -> int:
        """Get the number of members in a sorted set."""
        pass

    @abstractmethod
    async def zrange(self, key: str, start: int, end: int, withscores: bool = False) -> List[Any]:
        """Get a range of members in a sorted set."""
        pass

    @abstractmethod
    async def eval(self, script: str, keys: List[str], args: List[Any]) -> Any:
        """Execute a Lua script. Should raise NotImplementedError if not supported."""
        pass
