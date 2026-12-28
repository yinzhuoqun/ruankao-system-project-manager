from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class QaSuggestionsOut(BaseModel):
    hour: str
    items: list[str]
    source: Literal["ai", "fallback"] = "fallback"


class QaRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    conversation_id: int | None = None
    chapter_code: str | None = None


class ConversationOut(BaseModel):
    id: int
    title: str
    chapter_id: int | None = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class MessageOut(BaseModel):
    id: int
    role: str
    content: str
    citations: list | None = None
    created_at: datetime

    model_config = {"from_attributes": True}


class ConversationDetail(BaseModel):
    conversation: ConversationOut
    messages: list[MessageOut]
