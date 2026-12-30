from pydantic import BaseModel, Field


class QuizOptionOut(BaseModel):
    key: str
    text: str


class QuizQuestionOut(BaseModel):
    uid: str
    section_id: int | None = None
    number: int
    stem: str
    options: list[QuizOptionOut]
    answer: str
    analysis: str = ""
    # 当前用户最近一次作答情况，未作答时为空
    my_answer: str | None = None
    my_correct: bool | None = None


class QuizSectionOut(BaseModel):
    section_id: int
    document_id: int
    document_title: str
    title: str
    questions: list[QuizQuestionOut]


class QuizAnswerIn(BaseModel):
    section_id: int
    number: int = Field(ge=1, le=200)
    selected: str = Field(min_length=1, max_length=8)


class QuizAnswerOut(BaseModel):
    uid: str
    correct: bool
    answer: str
    analysis: str = ""
    my_answer: str
    my_correct: bool


class WrongQuestionGroup(BaseModel):
    document_id: int
    document_title: str
    day: int | None = None
    chapter_code: str | None = None
    chapter_title: str | None = None
    questions: list[QuizQuestionOut]


class WrongBookOut(BaseModel):
    total: int = 0
    groups: list[WrongQuestionGroup] = []


class MockStartIn(BaseModel):
    chapter_code: str | None = None
    count: int = Field(default=30, ge=5, le=75)


class MockQuestionOut(BaseModel):
    uid: str
    section_id: int
    number: int
    stem: str
    options: list[QuizOptionOut]
    document_title: str
    chapter_code: str | None = None
    chapter_title: str | None = None
    # digest：教材题；ai：AI 扩充题
    source: str = "digest"


class MockStartOut(BaseModel):
    questions: list[MockQuestionOut]
    # 建议答题时长（秒）
    duration_seconds: int


class MockAnswerIn(BaseModel):
    uid: str = Field(min_length=4, max_length=40)
    selected: str | None = None


class MockSubmitIn(BaseModel):
    answers: list[MockAnswerIn]
    duration_seconds: int = Field(default=0, ge=0, le=4 * 3600)


class MockResultQuestion(MockQuestionOut):
    answer: str
    analysis: str = ""
    selected: str | None = None
    correct: bool = False


class MockSubmitOut(BaseModel):
    total: int
    correct_count: int
    score: float
    duration_seconds: int
    questions: list[MockResultQuestion]


class MockGenerateIn(BaseModel):
    chapter_code: str | None = None


class MockGenerateOut(BaseModel):
    created: int
    skipped: int = 0


class MockStatsOut(BaseModel):
    digest: int = 0
    ai: int = 0
    total: int = 0
