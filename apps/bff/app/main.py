from fastapi import FastAPI
from .config import settings
from .routers import me, overview, monthly, daily, notifications

app = FastAPI(title="CloudCapital BFF", version="0.1.0", docs_url="/docs")

@app.get("/healthz")
def healthz(): return {"ok": True, "env": settings.ENV}

app.include_router(me.router)
app.include_router(overview.router)
app.include_router(monthly.router)
app.include_router(daily.router)
app.include_router(notifications.router)