from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

NoteColor = Literal["yellow", "green", "blue", "pink", "purple"]
NoteCategory = Literal["重点", "易错", "疑问", "待复习", "其他"]


class UserNoteCreate(BaseModel):
    section_id: int | None = None
    start_offset: int = Field(ge=0)
    end_offset: int = Field(ge=1)
    quote: str = Field(min_length=1, max_length=1000)
    note: str = Field(default="", max_length=2000)
    color: NoteColor = "yellow"
    category: NoteCategory = "重点"

    @field_validator("quote")
    @classmethod
    def quote_not_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("选中的文字不能为空")
        return value

    @model_validator(mode="after")
    def check_offsets(self) -> "UserNoteCreate":
        if self.end_offset <= self.start_offset:
            raise ValueError("结束位置必须大于起始位置")
        return self


class UserNoteUpdate(BaseModel):
    note: str | None = Field(default=None, max_length=2000)
    color: NoteColor | None = None
    category: NoteCategory | None = None


class UserNoteOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    document_id: int
    section_id: int | None = None
    start_offset: int
    end_offset: int
    quote: str
    note: str
    color: str
    category: str
    created_at: datetime
    updated_at: datetime
