from datetime import datetime

from pydantic import BaseModel, ConfigDict

from typing import Literal

PlanType = Literal["free", "pro", "enterprise"]

class CustomerCreate(BaseModel):
    name: str
    email: str
    phone: str | None = None
    plan: PlanType = "free"


class CustomerRead(CustomerCreate):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime