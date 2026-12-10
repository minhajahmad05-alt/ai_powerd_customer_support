from typing import Literal

from pydantic import BaseModel

KBCategory = Literal["billing", "technical", "account", "shipping", "general"]


class KBHit(BaseModel):
    text: str
    source: str
    title: str
    category: str
    section: str = ""
    score: float