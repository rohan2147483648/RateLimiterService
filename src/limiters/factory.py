from src.cache.base import BaseCache
from src.algorithms.base import BaseAlgorithm
from src.algorithms.token_bucket import TokenBucketAlgorithm
from src.algorithms.sliding_window import SlidingWindowLogAlgorithm
from src.algorithms.leaky_bucket import LeakyBucketAlgorithm

class RateLimiterFactory:
    """Factory for creating rate limiting algorithm instances based on config."""
    
    @staticmethod
    def create_algorithm(algorithm_name: str, cache: BaseCache) -> BaseAlgorithm:
        """
        Creates an algorithm strategy instance.
        
        Args:
            algorithm_name: Name of the algorithm (token-bucket, sliding-window, leaky-bucket)
            cache: Cache backend instance
            
        Returns:
            BaseAlgorithm: An algorithm instance
            
        Raises:
            ValueError: If the algorithm name is invalid
        """
        name_lower = algorithm_name.lower().strip()
        if name_lower == "token-bucket":
            return TokenBucketAlgorithm(cache)
        elif name_lower == "sliding-window":
            return SlidingWindowLogAlgorithm(cache)
        elif name_lower == "leaky-bucket":
            return LeakyBucketAlgorithm(cache)
        else:
            raise ValueError(f"Unsupported algorithm type: {algorithm_name}")
