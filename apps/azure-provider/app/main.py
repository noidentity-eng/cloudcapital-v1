import structlog
from fastapi import FastAPI
from .config import settings
from .stub import AzureStub
from .models import OverviewBasic

# Configure structured logging
structlog.configure(
    processors=[
        structlog.stdlib.filter_by_level,
        structlog.stdlib.add_logger_name,
        structlog.stdlib.add_log_level,
        structlog.stdlib.PositionalArgumentsFormatter(),
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
        structlog.processors.UnicodeDecoder(),
        structlog.processors.JSONRenderer()
    ],
    context_class=dict,
    logger_factory=structlog.stdlib.LoggerFactory(),
    wrapper_class=structlog.stdlib.BoundLogger,
    cache_logger_on_first_use=True,
)

logger = structlog.get_logger()

# Create FastAPI app
app = FastAPI(
    title="CloudCapital Azure Provider",
    description="Azure cost integration for CloudCapital (Stub)",
    version="0.1.0"
)

# Initialize Azure stub
azure_stub = AzureStub()


@app.get("/healthz")
async def health_check():
    """
    Health check endpoint
    """
    return {"status": "healthy", "service": "azure-provider", "type": "stub"}


@app.get("/overview/basic")
async def get_overview_basic():
    """
    Get basic overview data from Azure (stub)
    """
    logger.info("Azure basic overview requested")
    overview_data = azure_stub.get_basic_overview()
    return OverviewBasic(**overview_data)


@app.on_event("startup")
async def startup_event():
    logger.info("CloudCapital Azure Provider starting up", 
               env=settings.env, 
               port=settings.port)

@app.on_event("shutdown")
async def shutdown_event():
    logger.info("CloudCapital Azure Provider shutting down")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=settings.port,
        log_level=settings.log_level.lower(),
        reload=settings.env == "test"
    )














