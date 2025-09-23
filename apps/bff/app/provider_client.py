import asyncio
import random
import time
from typing import Dict, Any, Optional
import httpx
from fastapi import HTTPException
import structlog
from .config import settings

logger = structlog.get_logger()

class ProviderClient:
    def __init__(self):
        self.client = httpx.AsyncClient(
            base_url=str(settings.PROVIDER_BASE_URL),
            timeout=httpx.Timeout(connect=5.0, read=30.0, write=5.0, pool=5.0)
        )
    
    async def close(self):
        """Close the HTTP client"""
        await self.client.aclose()

# Global client instance
provider_client = ProviderClient()

async def call_provider(
    path: str,
    params: Dict[str, Any],
    headers: Dict[str, str],
    timeout_ms: int,
    method: str = "GET",
    body: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    """Call provider with retry logic and timeout"""
    
    # Remove refresh param from provider call
    provider_params = {k: v for k, v in params.items() if k != "refresh"}
    
    # Convert timeout to seconds
    timeout_seconds = timeout_ms / 1000.0
    
    # First attempt
    try:
        if method.upper() == "GET":
            response = await provider_client.client.get(
                path,
                params=provider_params,
                headers=headers,
                timeout=timeout_seconds
            )
        elif method.upper() == "POST":
            response = await provider_client.client.post(
                path,
                params=provider_params,
                headers=headers,
                json=body,
                timeout=timeout_seconds
            )
        else:
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported HTTP method: {method}"
            )
        
        # Handle successful response
        if response.status_code == 200:
            return response.json()
        
        # Handle client errors (4xx) - bubble up
        if 400 <= response.status_code < 500:
            if response.status_code == 429:
                # Rate limited - no retry
                logger.warn(
                    "Provider rate limited",
                    status_code=response.status_code,
                    path=path
                )
            raise HTTPException(
                status_code=response.status_code,
                detail=f"Provider error: {response.text}"
            )
        
        # Handle server errors (5xx) - retry once
        if response.status_code >= 500:
            logger.warn(
                "Provider server error, retrying",
                status_code=response.status_code,
                path=path
            )
            raise HTTPException(
                status_code=response.status_code,
                detail=f"Provider server error: {response.text}"
            )
            
    except httpx.TimeoutException:
        logger.error(
            "Provider request timeout",
            path=path,
            timeout_ms=timeout_ms
        )
        raise HTTPException(
            status_code=504,
            detail="Provider request timeout"
        )
    except httpx.RequestError as e:
        logger.error(
            "Provider request error",
            path=path,
            error=str(e)
        )
        raise HTTPException(
            status_code=502,
            detail="Provider connection error"
        )
    except HTTPException:
        # Re-raise HTTP exceptions from provider
        raise
    except Exception as e:
        logger.error(
            "Unexpected provider error",
            path=path,
            error=str(e)
        )
        raise HTTPException(
            status_code=500,
            detail="Internal server error"
        )
    
    # Retry logic for 5xx errors
    try:
        # Calculate jittered backoff
        backoff_ms = random.randint(
            settings.RETRY_BACKOFF_MIN_MS,
            settings.RETRY_BACKOFF_MAX_MS
        )
        await asyncio.sleep(backoff_ms / 1000.0)
        
        logger.info(
            "Retrying provider request",
            path=path,
            backoff_ms=backoff_ms
        )
        
        # Retry attempt
        if method.upper() == "GET":
            response = await provider_client.client.get(
                path,
                params=provider_params,
                headers=headers,
                timeout=timeout_seconds
            )
        elif method.upper() == "POST":
            response = await provider_client.client.post(
                path,
                params=provider_params,
                headers=headers,
                json=body,
                timeout=timeout_seconds
            )
        else:
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported HTTP method: {method}"
            )
        
        if response.status_code == 200:
            return response.json()
        
        # If retry also fails, raise the error
        raise HTTPException(
            status_code=response.status_code,
            detail=f"Provider error after retry: {response.text}"
        )
        
    except httpx.TimeoutException:
        logger.error(
            "Provider retry timeout",
            path=path,
            timeout_ms=timeout_ms
        )
        raise HTTPException(
            status_code=504,
            detail="Provider request timeout after retry"
        )
    except httpx.RequestError as e:
        logger.error(
            "Provider retry error",
            path=path,
            error=str(e)
        )
        raise HTTPException(
            status_code=502,
            detail="Provider connection error after retry"
        )
    except HTTPException:
        # Re-raise HTTP exceptions from provider
        raise
    except Exception as e:
        logger.error(
            "Unexpected provider retry error",
            path=path,
            error=str(e)
        )
        raise HTTPException(
            status_code=500,
            detail="Internal server error after retry"
        )
