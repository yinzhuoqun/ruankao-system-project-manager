from pydantic import BaseModel, Field


class StudyHeartbeatIn(BaseModel):
    document_id: int
    # 单次上报的增量时长，限制上限避免异常数据
    seconds: int = Field(ge=1, le=600)


class StudySummaryOut(BaseModel):
    # 今日全站所有文档累计秒数
    today_seconds: int = 0
    # 当前文档今日累计秒数
    document_today_seconds: int = 0
    # 当前文档历史累计秒数
    document_seconds: int = 0
    # 当前用户历史累计秒数
    total_seconds: int = 0


class StudyLeaderboardItem(BaseModel):
    rank: int
    user_id: int
    username: str
    goal: str = ""
    seconds: int
    study_days: int = 0
    document_count: int = 0
    note_count: int = 0
    is_me: bool = False


class StudyLeaderboardOut(BaseModel):
    period: str
    participant_count: int = 0
    items: list[StudyLeaderboardItem]
    my_seconds: int = 0
    my_rank: int | None = None
    my_study_days: int = 0
    my_document_count: int = 0
    my_streak_days: int = 0
    my_note_count: int = 0
    my_goal: str = ""
