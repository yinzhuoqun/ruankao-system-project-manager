from datetime import datetime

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


class StudyHomeDocument(BaseModel):
    """首页「继续学习」推荐继续阅读的文档及其阅读进度。"""

    document_id: int
    title: str
    day: int | None = None
    chapter_code: str | None = None
    chapter_title: str | None = None
    section_id: int | None = None
    document_ratio: float = 0.0
    # 为空表示该文档尚未开始阅读（例如推荐从第一篇开始）
    updated_at: datetime | None = None


class StudyHomeOut(BaseModel):
    continue_document: StudyHomeDocument | None = None
    learning_document_count: int = 0
    started_document_count: int = 0
    completed_document_count: int = 0
    today_seconds: int = 0
    total_seconds: int = 0
    streak_days: int = 0


class StudyLeaderboardItem(BaseModel):
    rank: int
    user_id: int
    username: str
    goal: str = ""
    seconds: int
    study_days: int = 0
    document_count: int = 0
    note_count: int = 0
    # 多维度排行展示字段
    streak_days: int = 0
    completed_document_count: int = 0
    quiz_answered: int = 0
    quiz_correct: int = 0
    quiz_accuracy: float = 0.0
    is_me: bool = False


class StudyLeaderboardOut(BaseModel):
    period: str
    # time：学习时长；streak：连续打卡；documents：学完文档；quiz：刷题正确率
    metric: str = "time"
    participant_count: int = 0
    items: list[StudyLeaderboardItem]
    my_seconds: int = 0
    my_rank: int | None = None
    my_study_days: int = 0
    my_document_count: int = 0
    my_streak_days: int = 0
    my_note_count: int = 0
    my_completed_document_count: int = 0
    my_quiz_answered: int = 0
    my_quiz_correct: int = 0
    my_quiz_accuracy: float = 0.0
    my_goal: str = ""
