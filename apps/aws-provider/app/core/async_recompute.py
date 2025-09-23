"""Async recompute system for cache misses."""

import asyncio
import time
from typing import Dict, Any, Optional, Callable
from datetime import datetime, timezone
import structlog
import boto3
from concurrent.futures import ThreadPoolExecutor

from ..config import settings

logger = structlog.get_logger()


class AsyncRecomputeEngine:
    """Background recompute engine for cache misses."""
    
    def __init__(self, ddb_client, cached_cost_table: str):
        self.ddb_client = ddb_client
        self.cached_cost_table = cached_cost_table
        self.executor = ThreadPoolExecutor(max_workers=5)
        self._recompute_tasks: Dict[str, asyncio.Task] = {}
    
    async def trigger_recompute(self, 
                               tenant_id: str, 
                               endpoint: str, 
                               compute_func: Callable,
                               *args, **kwargs) -> None:
        """Trigger async recompute for cache miss."""
        try:
            cache_key = f"{tenant_id}#{endpoint}"
            
            # Check if recompute is already in progress
            if cache_key in self._recompute_tasks:
                logger.info("Recompute already in progress", 
                           tenant_id=tenant_id, endpoint=endpoint)
                return
            
            # Start async recompute
            task = asyncio.create_task(
                self._recompute_worker(tenant_id, endpoint, compute_func, *args, **kwargs)
            )
            self._recompute_tasks[cache_key] = task
            
            logger.info("Triggered async recompute", 
                       tenant_id=tenant_id, endpoint=endpoint)
            
        except Exception as e:
            logger.error("Failed to trigger recompute", 
                        tenant_id=tenant_id, endpoint=endpoint, error=str(e))
    
    async def _recompute_worker(self, 
                               tenant_id: str, 
                               endpoint: str, 
                               compute_func: Callable,
                               *args, **kwargs) -> None:
        """Background worker for recompute."""
        try:
            # Run compute function in thread pool
            loop = asyncio.get_event_loop()
            result = await loop.run_in_executor(
                self.executor, compute_func, *args, **kwargs
            )
            
            # Store result in DynamoDB
            await self._store_cached_result(tenant_id, endpoint, result)
            
            logger.info("Recompute completed", 
                       tenant_id=tenant_id, endpoint=endpoint)
            
        except Exception as e:
            logger.error("Recompute failed", 
                        tenant_id=tenant_id, endpoint=endpoint, error=str(e))
        finally:
            # Clean up task reference
            cache_key = f"{tenant_id}#{endpoint}"
            self._recompute_tasks.pop(cache_key, None)
    
    async def _store_cached_result(self, 
                                  tenant_id: str, 
                                  endpoint: str, 
                                  result: Dict[str, Any]) -> None:
        """Store recomputed result in DynamoDB."""
        try:
            current_time = datetime.now(timezone.utc)
            iso_minute = current_time.strftime('%Y-%m-%dT%H:%M:00Z')
            
            # Calculate TTL (48 hours from now)
            ttl = int(current_time.timestamp()) + (48 * 3600)
            
            item = {
                'PK': {'S': f'TENANT#{tenant_id}'},
                'SK': {'S': f'SNAPSHOT#{iso_minute}'},
                'endpoint': {'S': endpoint},
                'data': {'S': str(result)},  # Store as JSON string
                'last_updated_utc': {'S': current_time.isoformat()},
                'ttl': {'N': str(ttl)}
            }
            
            # Put item in DynamoDB
            self.ddb_client.put_item(
                TableName=self.cached_cost_table,
                Item=item
            )
            
            logger.info("Cached result stored", 
                       tenant_id=tenant_id, endpoint=endpoint, ttl=ttl)
            
        except Exception as e:
            logger.error("Failed to store cached result", 
                        tenant_id=tenant_id, endpoint=endpoint, error=str(e))
    
    def get_recompute_status(self, tenant_id: str, endpoint: str) -> bool:
        """Check if recompute is in progress."""
        cache_key = f"{tenant_id}#{endpoint}"
        return cache_key in self._recompute_tasks
    
    def cleanup_completed_tasks(self):
        """Clean up completed recompute tasks."""
        completed_keys = []
        for key, task in self._recompute_tasks.items():
            if task.done():
                completed_keys.append(key)
        
        for key in completed_keys:
            self._recompute_tasks.pop(key, None)
        
        if completed_keys:
            logger.info("Cleaned up completed tasks", count=len(completed_keys))


class CacheManager:
    """Enhanced cache manager with DynamoDB backend."""
    
    def __init__(self, ddb_client, cached_cost_table: str):
        self.ddb_client = ddb_client
        self.cached_cost_table = cached_cost_table
        self.recompute_engine = AsyncRecomputeEngine(ddb_client, cached_cost_table)
        self._in_memory_cache: Dict[str, Dict[str, Any]] = {}
        self._cache_times: Dict[str, float] = {}
        self._cache_ttl = 300  # 5 minutes for in-memory cache
    
    def get_cached_result(self, 
                         tenant_id: str, 
                         endpoint: str, 
                         params_hash: str = "") -> Optional[Dict[str, Any]]:
        """Get cached result from in-memory cache or DynamoDB."""
        try:
            # Check in-memory cache first
            cache_key = f"{tenant_id}#{endpoint}#{params_hash}"
            if self._is_in_memory_cache_valid(cache_key):
                result = self._in_memory_cache[cache_key]
                logger.info("Cache hit (in-memory)", 
                           tenant_id=tenant_id, endpoint=endpoint)
                return result
            
            # Check DynamoDB cache
            ddb_result = self._get_dynamodb_cached_result(tenant_id, endpoint)
            if ddb_result:
                # Store in in-memory cache for faster access
                self._in_memory_cache[cache_key] = ddb_result
                self._cache_times[cache_key] = time.time()
                
                logger.info("Cache hit (DynamoDB)", 
                           tenant_id=tenant_id, endpoint=endpoint)
                return ddb_result
            
            logger.info("Cache miss", tenant_id=tenant_id, endpoint=endpoint)
            return None
            
        except Exception as e:
            logger.error("Cache retrieval failed", 
                        tenant_id=tenant_id, endpoint=endpoint, error=str(e))
            return None
    
    def _is_in_memory_cache_valid(self, cache_key: str) -> bool:
        """Check if in-memory cache entry is valid."""
        if cache_key not in self._in_memory_cache:
            return False
        
        cache_time = self._cache_times.get(cache_key, 0)
        return time.time() - cache_time < self._cache_ttl
    
    def _get_dynamodb_cached_result(self, 
                                   tenant_id: str, 
                                   endpoint: str) -> Optional[Dict[str, Any]]:
        """Get cached result from DynamoDB."""
        try:
            # Query for latest cached result for this tenant and endpoint
            response = self.ddb_client.query(
                TableName=self.cached_cost_table,
                KeyConditionExpression='PK = :pk AND begins_with(SK, :sk_prefix)',
                ExpressionAttributeValues={
                    ':pk': {'S': f'TENANT#{tenant_id}'},
                    ':sk_prefix': {'S': 'SNAPSHOT#'}
                },
                ScanIndexForward=False,  # Get latest first
                Limit=1
            )
            
            if not response.get('Items'):
                return None
            
            item = response['Items'][0]
            
            # Check if result is recent (within 5 minutes)
            last_updated_str = item.get('last_updated_utc', {}).get('S', '')
            if not last_updated_str:
                return None
            
            try:
                last_updated = datetime.fromisoformat(last_updated_str.replace('Z', '+00:00'))
                if (datetime.now(timezone.utc) - last_updated).total_seconds() > 300:  # 5 minutes
                    return None
            except ValueError:
                return None
            
            # Parse and return result
            data_str = item.get('data', {}).get('S', '{}')
            import json
            result = json.loads(data_str)
            
            # Add degraded flag for cached results
            result['degraded'] = True
            result['last_updated_utc'] = last_updated_str
            
            return result
            
        except Exception as e:
            logger.error("DynamoDB cache retrieval failed", 
                        tenant_id=tenant_id, endpoint=endpoint, error=str(e))
            return None
    
    def store_result(self, 
                    tenant_id: str, 
                    endpoint: str, 
                    result: Dict[str, Any], 
                    params_hash: str = "") -> None:
        """Store result in both in-memory and DynamoDB caches."""
        try:
            # Store in in-memory cache
            cache_key = f"{tenant_id}#{endpoint}#{params_hash}"
            self._in_memory_cache[cache_key] = result
            self._cache_times[cache_key] = time.time()
            
            # Store in DynamoDB (async)
            asyncio.create_task(
                self.recompute_engine._store_cached_result(tenant_id, endpoint, result)
            )
            
            logger.info("Result stored in cache", 
                       tenant_id=tenant_id, endpoint=endpoint)
            
        except Exception as e:
            logger.error("Failed to store result in cache", 
                        tenant_id=tenant_id, endpoint=endpoint, error=str(e))
    
    def trigger_recompute(self, 
                         tenant_id: str, 
                         endpoint: str, 
                         compute_func: Callable,
                         *args, **kwargs) -> None:
        """Trigger async recompute for cache miss."""
        asyncio.create_task(
            self.recompute_engine.trigger_recompute(
                tenant_id, endpoint, compute_func, *args, **kwargs
            )
        )
    
    def cleanup_expired_cache(self):
        """Clean up expired in-memory cache entries."""
        current_time = time.time()
        expired_keys = [
            key for key, cache_time in self._cache_times.items()
            if current_time - cache_time >= self._cache_ttl
        ]
        
        for key in expired_keys:
            self._in_memory_cache.pop(key, None)
            self._cache_times.pop(key, None)
        
        if expired_keys:
            logger.info("Cleaned up expired cache entries", count=len(expired_keys))


# Global instance (will be initialized with DDB client)
cache_manager = None
