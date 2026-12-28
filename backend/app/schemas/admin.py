from datetime import datetime

from pydantic import BaseModel, Field


class AdminUserOut(BaseModel):
    id: int
    username: str
    email: str | None = None
    goal: str = ""
    created_at: datetime
    last_seen_at: datetime | None = None
    is_admin: bool = False
    login_disabled: bool = False
    ai_disabled: bool = False
    ai_call_count: int = 0
    ai_scene_counts: dict[str, int] = Field(default_factory=dict)
    last_ai_at: datetime | None = None
    conversation_count: int = 0
    message_count: int = 0


class AdminUserUpdate(BaseModel):
    is_admin: bool | None = None
    login_disabled: bool | None = None
    ai_disabled: bool | None = None


class AiUsageLogOut(BaseModel):
    id: int
    user_id: int
    username: str
    scene: str
    model: str | None = None
    detail: str = ""
    created_at: datetime

    model_config = {"from_attributes": True}
