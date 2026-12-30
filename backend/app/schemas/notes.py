from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

NoteCategory = Literal["考点", "必备", "易错", "疑问", "待复习", "其他"]
# 分类与标记颜色一一对应，看到颜色即可判断笔记类型
CATEGORY_COLORS: dict[str, str] = {
    "考点": "yellow",
    "必备": "orange",
    "易错": "red",
    "疑问": "blue",
    "待复习": "purple",
    "其他": "gray",
}


class UserNoteCreate(BaseModel):
    section_id: int | None = None
    start_offset: int = Field(ge=0)
    end_offset: int = Field(ge=1)
    quote: str = Field(min_length=1, max_length=1000)
    note: str = Field(default="", max_length=2000)
    category: NoteCategory = "考点"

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


class UserNoteListItemOut(UserNoteOut):
    """笔记聚合页条目：附带来源文档 / 章节 / 小节信息，便于跳回原文。"""

    document_title: str
    day: int | None = None
    chapter_code: str | None = None
    chapter_title: str | None = None
    section_title: str | None = None
