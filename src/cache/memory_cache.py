import asyncio
import time
from typing import Any, Dict, List, Optional, Tuple
from src.cache.base import BaseCache

class MemoryCache(BaseCache):
    """In-memory thread-safe implementation of BaseCache for local fallback."""
    
    def __init__(self) -> None:
        self._kv_store: Dict[str, Tuple[Any, Optional[float]]] = {}
        self._lock = asyncio.Lock()
        self._connected = False
        self._prune_task: Optional[asyncio.Task] = None

    async def connect(self) -> None:
        self._connected = True
        self._prune_task = asyncio.create_task(self._periodic_pruning())

    async def close(self) -> None:
        self._connected = False
        if self._prune_task:
            self._prune_task.cancel()
            try:
                await self._prune_task
            except asyncio.CancelledError:
                pass

    async def is_connected(self) -> bool:
        return self._connected

    def _is_expired(self, expire_at: Optional[float]) -> bool:
        if expire_at is None:
            return False
        return time.time() > expire_at

    async def get(self, key: str) -> Optional[str]:
        async with self._lock:
            if key not in self._kv_store:
                return None
            val, expire_at = self._kv_store[key]
            if self._is_expired(expire_at):
                del self._kv_store[key]
                return None
            return str(val)

    async def set(self, key: str, value: str, expire: Optional[int] = None) -> None:
        async with self._lock:
            expire_at = time.time() + expire if expire is not None else None
            self._kv_store[key] = (value, expire_at)

    async def delete(self, key: str) -> None:
        async with self._lock:
            if key in self._kv_store:
                del self._kv_store[key]

    async def hgetall(self, key: str) -> Dict[str, str]:
        async with self._lock:
            if key not in self._kv_store:
                return {}
            val, expire_at = self._kv_store[key]
            if self._is_expired(expire_at):
                del self._kv_store[key]
                return {}
            if not isinstance(val, dict):
                return {}
            return {k: str(v) for k, v in val.items()}

    async def hset(self, key: str, mapping: Dict[str, Any], expire: Optional[int] = None) -> None:
        async with self._lock:
            expire_at = time.time() + expire if expire is not None else None
            
            # Load existing hash or initialize
            existing_val = {}
            if key in self._kv_store:
                val, exp = self._kv_store[key]
                if not self._is_expired(exp) and isinstance(val, dict):
                    existing_val = val
                    if expire is None:
                        expire_at = exp  # Preserve existing expiration if not specified
            
            for k, v in mapping.items():
                existing_val[k] = str(v)
                
            self._kv_store[key] = (existing_val, expire_at)

    async def zadd(self, key: str, mapping: Dict[str, float], expire: Optional[int] = None) -> None:
        async with self._lock:
            expire_at = time.time() + expire if expire is not None else None
            
            existing_val = {}
            if key in self._kv_store:
                val, exp = self._kv_store[key]
                if not self._is_expired(exp) and isinstance(val, dict):
                    existing_val = val
                    if expire is None:
                        expire_at = exp
            
            for member, score in mapping.items():
                existing_val[member] = float(score)
                
            self._kv_store[key] = (existing_val, expire_at)

    async def zremrangebyscore(self, key: str, min_score: float, max_score: float) -> int:
        async with self._lock:
            if key not in self._kv_store:
                return 0
            val, expire_at = self._kv_store[key]
            if self._is_expired(expire_at):
                del self._kv_store[key]
                return 0
            if not isinstance(val, dict):
                return 0
            
            removed = 0
            updated_dict = {}
            for member, score in val.items():
                if min_score <= score <= max_score:
                    removed += 1
                else:
                    updated_dict[member] = score
            self._kv_store[key] = (updated_dict, expire_at)
            return removed

    async def zcard(self, key: str) -> int:
        async with self._lock:
            if key not in self._kv_store:
                return 0
            val, expire_at = self._kv_store[key]
            if self._is_expired(expire_at):
                del self._kv_store[key]
                return 0
            if not isinstance(val, dict):
                return 0
            return len(val)

    async def zrange(self, key: str, start: int, end: int, withscores: bool = False) -> List[Any]:
        async with self._lock:
            if key not in self._kv_store:
                return []
            val, expire_at = self._kv_store[key]
            if self._is_expired(expire_at):
                del self._kv_store[key]
                return []
            if not isinstance(val, dict):
                return []
            
            # Sort items by score, then member
            sorted_items = sorted(val.items(), key=lambda item: (item[1], item[0]))
            
            # End index resolution for python slicing
            if end == -1:
                sliced = sorted_items[start:]
            else:
                sliced = sorted_items[start:end + 1]
                
            if withscores:
                return sliced
            return [member for member, _ in sliced]

    async def eval(self, script: str, keys: List[str], args: List[Any]) -> Any:
        raise NotImplementedError("Lua script evaluation is not supported in MemoryCache.")

    async def _periodic_pruning(self) -> None:
        """Periodically remove expired keys to prevent memory leak."""
        while self._connected:
            try:
                await asyncio.sleep(60)  # Prune every minute
                async with self._lock:
                    now = time.time()
                    expired_keys = [
                        k for k, (_, expire_at) in self._kv_store.items()
                        if expire_at is not None and now > expire_at
                    ]
                    for k in expired_keys:
                        del self._kv_store[k]
            except asyncio.CancelledError:
                break
            except Exception:
                pass
