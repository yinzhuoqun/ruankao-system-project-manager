from pydantic import BaseModel, Field


class CaseQuestionOut(BaseModel):
    number: int
    text: str


class CasePointOut(BaseModel):
    index: int
    question_number: int
    text: str


class CaseOut(BaseModel):
    uid: str
    section_id: int
    document_id: int
    document_title: str
    day: int | None = None
    chapter_code: str | None = None
    chapter_title: str | None = None
    title: str
    background: str = ""
    questions: list[CaseQuestionOut] = []
    points: list[CasePointOut] = []


class CaseCheckOut(BaseModel):
    case_uid: str
    point_index: int


class CaseCheckIn(BaseModel):
    point_index: int = Field(ge=0)
    checked: bool
