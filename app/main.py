from contextlib import asynccontextmanager

from fastapi import FastAPI

import app.models  # noqa: F401  (registers all tables on Base.metadata)
from app.api import copilot, customers, kb, memories, tickets
from app.core.database import Base, engine


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title="AI-Powerd Customer Support Copilot",
    version="0.1.0",
    lifespan=lifespan,
)

app.include_router(customers.router)
app.include_router(tickets.router)
app.include_router(kb.router)
app.include_router(memories.router)
app.include_router(copilot.router)


@app.get("/", include_in_schema=False)
def root() -> dict[str, str]:
    return {"service": "Customer Support Copilot", "docs": "/docs"}


@app.get("/health", tags=["system"])
def health() -> dict[str, str]:
    return {"status": "ok"}