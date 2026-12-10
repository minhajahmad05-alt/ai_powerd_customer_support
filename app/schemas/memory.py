from pydantic import BaseModel


class MemoryCreate(BaseModel):
    text: str
    infer: bool = True


class MemoryEvent(BaseModel):
    id: str | None = None
    memory: str
    event: str = ""


class MemoryHit(BaseModel):
    id: str | None = None
    memory: str
    score: float | None = None