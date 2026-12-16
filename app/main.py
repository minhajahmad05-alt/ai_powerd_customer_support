from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI

import app.models  # noqa: F401  (registers all tables on Base.metadata)
from app.api import copilot, customers, kb, memories, tickets
from app.core.config import settings
from app.core.database import Base, engine
from app.core.security import require_api_key, validate_production_config

IS_PRODUCTION = settings.app_env == "production"


@asynccontextmanager
async def lifespan(_: FastAPI):
    validate_production_config()  # refuse to start in production without an API key
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title="AI-Powered Customer Support Copilot",
    version="0.1.0",
    lifespan=lifespan,
    # No interactive docs or schema on a production server
    docs_url=None if IS_PRODUCTION else "/docs",
    redoc_url=None,
    openapi_url=None if IS_PRODUCTION else "/openapi.json",
)

protected = [Depends(require_api_key)]
app.include_router(customers.router, dependencies=protected)
app.include_router(tickets.router, dependencies=protected)
app.include_router(kb.router, dependencies=protected)
app.include_router(memories.router, dependencies=protected)
app.include_router(copilot.router, dependencies=protected)


@app.get("/", include_in_schema=False)
def root() -> dict[str, str]:
        return {"service": "Customer Support Copilot", "docs": "/docs", "build": "pipeline-test-1"}


@app.get("/health", tags=["system"])
def health() -> dict[str, str]:
    return {"status": "ok"}