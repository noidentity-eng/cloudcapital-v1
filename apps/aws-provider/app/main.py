import structlog
from fastapi import FastAPI
from .config import settings
from .routers import basic, monthly, daily, notifications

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
    title="CloudCapital AWS Provider",
    description="AWS Cost Explorer integration for CloudCapital",
    version="0.1.2"
)

# Include routers
app.include_router(basic.router, tags=["basic"])
app.include_router(monthly.router, tags=["monthly"])
app.include_router(daily.router, tags=["daily"])
app.include_router(notifications.router, tags=["notifications"])


@app.get("/healthz")
async def health_check():
    """
    Health check endpoint
    """
    return {"status": "healthy", "service": "aws-provider"}


@app.on_event("startup")
async def startup_event():
    logger.info("CloudCapital AWS Provider starting up", 
               env=settings.ENV, 
               port=settings.PORT,
               aws_region=settings.AWS_REGION)

@app.on_event("shutdown")
async def shutdown_event():
    logger.info("CloudCapital AWS Provider shutting down")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=settings.PORT,
        log_level=settings.LOG_LEVEL.lower(),
        reload=settings.ENV == "test"
    )



