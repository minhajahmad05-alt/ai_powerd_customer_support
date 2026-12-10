from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict

StatusType = Literal["open", "pending", "resolved"]
PriorityType = Literal["low", "medium", "high"]
CategoryType = Literal["billing", "technical", "account", "shipping", "general"]


class TicketCreate(BaseModel):
    customer_id: int
    subject: str
    body: str
    priority: PriorityType = "medium"
    category: CategoryType = "general"


class TicketUpdate(BaseModel):
    status: StatusType | None = None
    priority: PriorityType | None = None
    category: CategoryType | None = None


class TicketRead(TicketCreate):
    model_config = ConfigDict(from_attributes=True)

    id: int
    status: StatusType
    created_at: datetime
    updated_at: datetime