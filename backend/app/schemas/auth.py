from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

EMAIL_PATTERN = r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)+$"
CODE_PATTERN = r"^\d{6}$"

EmailCodePurpose = Literal["register", "bind_email", "reset_password"]


class SendEmailCodeRequest(BaseModel):
    email: str = Field(min_length=5, max_length=255, pattern=EMAIL_PATTERN)
    purpose: EmailCodePurpose


class RegisterRequest(BaseModel):
    username: str = Field(min_length=3, max_length=32, pattern=r"^[A-Za-z0-9_]+$")
    email: str = Field(min_length=5, max_length=255, pattern=EMAIL_PATTERN)
    code: str = Field(pattern=CODE_PATTERN)
    password: str = Field(min_length=6, max_length=64)


class SetEmailRequest(BaseModel):
    email: str = Field(min_length=5, max_length=255, pattern=EMAIL_PATTERN)
    code: str = Field(pattern=CODE_PATTERN)


class ResetPasswordRequest(BaseModel):
    email: str = Field(min_length=5, max_length=255, pattern=EMAIL_PATTERN)
    code: str = Field(pattern=CODE_PATTERN)
    new_password: str = Field(min_length=6, max_length=64)


class LoginRequest(BaseModel):
    username: str
    password: str


class ChangePasswordRequest(BaseModel):
    old_password: str = Field(min_length=1, max_length=64)
    new_password: str = Field(min_length=6, max_length=64)


class SetGoalRequest(BaseModel):
    goal: str = Field(default="", max_length=60)


class GoalSuggestionsOut(BaseModel):
    items: list[str]
    source: Literal["ai", "fallback"] = "fallback"


class UserOut(BaseModel):
    id: int
    username: str
    email: str | None = None
    goal: str = ""
    is_admin: bool = False
    created_at: datetime

    model_config = {"from_attributes": True}


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut
