"""Simple in-process TTL cache decorator."""

import time
from typing import Any, Callable, Optional, Dict
from functools import wraps


def ttl_cache(ttl_sec: int, key_fn: Optional[Callable] = None):
    """TTL cache decorator for function results.
    
    Args:
        ttl_sec: Time to live in seconds
        key_fn: Optional function to generate cache key from args/kwargs
        
    Returns:
        Decorated function with TTL caching
    """
    cache: Dict[str, tuple] = {}
    
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args, **kwargs) -> Any:
            # Generate cache key
            if key_fn:
                cache_key = key_fn(*args, **kwargs)
            else:
                cache_key = f"{func.__name__}:{str(args)}:{str(sorted(kwargs.items()))}"
            
            # Check if cached result is still valid
            if cache_key in cache:
                result, timestamp = cache[cache_key]
                if time.time() - timestamp < ttl_sec:
                    return result
                else:
                    # Remove expired entry
                    del cache[cache_key]
            
            # Call function and cache result
            result = func(*args, **kwargs)
            cache[cache_key] = (result, time.time())
            
            return result
        
        # Add cache management methods
        wrapper.cache_clear = lambda: cache.clear()
        wrapper.cache_info = lambda: {
            'size': len(cache),
            'keys': list(cache.keys())
        }
        
        return wrapper
    
    return decorator











