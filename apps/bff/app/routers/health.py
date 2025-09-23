from fastapi import APIRouter
from ..cache import CacheClient
import structlog

logger = structlog.get_logger()
router = APIRouter()
cache = CacheClient()


@router.get("/healthz")
async def health_check():
    """
    Health check endpoint
    """
    redis_healthy = cache.health_check()
    
    status = "healthy" if redis_healthy else "unhealthy"
    
    return {
        "status": status,
        "redis": "healthy" if redis_healthy else "unhealthy"
    }














