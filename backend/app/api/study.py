from datetime import date, datetime, timedelta, timezone
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.core.config import settings
from app.db.models import Document, StudyLog, User
from app.schemas.study import (
    StudyHeartbeatIn,
    StudyLeaderboardItem,
    StudyLeaderboardOut,
    StudySummaryOut,
)

router = APIRouter(prefix="/study", tags=["study"])


def study_today() -> date:
    """按配置时区（默认东八区）切分学习日期。"""
    tz = timezone(timedelta(hours=settings.register_tz_offset_hours))
    return datetime.now(tz).date()


def _sum_seconds(db: Session, *conditions) -> int:
    value = db.scalar(
        select(func.coalesce(func.sum(StudyLog.duration_seconds), 0)).where(*conditions)
    )
    return int(value or 0)


def _summary(db: Session, user_id: int, document_id: int | None = None) -> StudySummaryOut:
    today = study_today()
    today_seconds = _sum_seconds(db, StudyLog.user_id == user_id, StudyLog.study_date == today)
    total_seconds = _sum_seconds(db, StudyLog.user_id == user_id)
    document_today_seconds = 0
    document_seconds = 0
    if document_id is not None:
        document_today_seconds = _sum_seconds(
            db,
            StudyLog.user_id == user_id,
            StudyLog.document_id == document_id,
            StudyLog.study_date == today,
        )
        document_seconds = _sum_seconds(
            db, StudyLog.user_id == user_id, StudyLog.document_id == document_id
        )
    return StudySummaryOut(
        today_seconds=today_seconds,
        document_today_seconds=document_today_seconds,
        document_seconds=document_seconds,
        total_seconds=total_seconds,
    )


@router.post("/heartbeat", response_model=StudySummaryOut)
def study_heartbeat(
    payload: StudyHeartbeatIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> StudySummaryOut:
    if db.get(Document, payload.document_id) is None:
        raise HTTPException(status_code=404, detail="文档不存在")
    today = study_today()
    conditions = (
        StudyLog.user_id == user.id,
        StudyLog.document_id == payload.document_id,
        StudyLog.study_date == today,
    )
    row = db.scalar(select(StudyLog).where(*conditions))
    if row is None:
        row = StudyLog(
            user_id=user.id,
            document_id=payload.document_id,
            study_date=today,
            duration_seconds=payload.seconds,
        )
        db.add(row)
        try:
            db.commit()
        except IntegrityError:
            # 并发上报时另一请求已创建当天记录，回退为累加
            db.rollback()
            row = db.scalar(select(StudyLog).where(*conditions))
            if row is None:
                raise
            row.duration_seconds += payload.seconds
            db.commit()
    else:
        row.duration_seconds += payload.seconds
        db.commit()
    return _summary(db, user.id, payload.document_id)


@router.get("/summary", response_model=StudySummaryOut)
def study_summary(
    document_id: int | None = Query(default=None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> StudySummaryOut:
    return _summary(db, user.id, document_id)


@router.get("/leaderboard", response_model=StudyLeaderboardOut)
def study_leaderboard(
    period: Literal["today", "week", "month", "all"] = Query(default="today"),
    limit: int = Query(default=20, ge=1, le=100),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> StudyLeaderboardOut:
    today = study_today()
    if period == "today":
        start = today
    elif period == "week":
        start = today - timedelta(days=today.weekday())
    elif period == "month":
        start = today.replace(day=1)
    else:
        start = None

    filters = [] if start is None else [StudyLog.study_date >= start]
    rows = db.execute(
        select(
            User.id,
            User.username,
            func.sum(StudyLog.duration_seconds).label("seconds"),
        )
        .join(StudyLog, StudyLog.user_id == User.id)
        .where(*filters)
        .group_by(User.id, User.username)
        .order_by(func.sum(StudyLog.duration_seconds).desc(), User.id)
        .limit(limit)
    ).all()
    items = [
        StudyLeaderboardItem(
            rank=index + 1,
            user_id=uid,
            username=username,
            seconds=int(seconds or 0),
            is_me=uid == user.id,
        )
        for index, (uid, username, seconds) in enumerate(rows)
    ]
    my_seconds = _sum_seconds(db, StudyLog.user_id == user.id, *filters)
    my_rank: int | None = None
    if my_seconds > 0:
        ranked = (
            select(
                StudyLog.user_id,
                func.sum(StudyLog.duration_seconds).label("seconds"),
            )
            .where(*filters)
            .group_by(StudyLog.user_id)
            .subquery()
        )
        greater = db.scalar(
            select(func.count()).select_from(ranked).where(ranked.c.seconds > my_seconds)
        )
        my_rank = int(greater or 0) + 1
    return StudyLeaderboardOut(
        period=period,
        items=items,
        my_seconds=my_seconds,
        my_rank=my_rank,
    )
