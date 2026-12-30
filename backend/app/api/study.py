from datetime import date, datetime, timedelta, timezone
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import case, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.api.documents import COMPLETED_DOCUMENT_RATIO
from app.core.config import settings
from app.db.models import (
    Chapter,
    Document,
    StudyLog,
    User,
    UserDocumentProgress,
    UserNote,
    UserQuizAnswer,
)
from app.schemas.study import (
    StudyHeartbeatIn,
    StudyHomeDocument,
    StudyHomeOut,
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


def _streak_from_dates(dates: set[date], today: date) -> int:
    if today in dates:
        cursor = today
    elif today - timedelta(days=1) in dates:
        cursor = today - timedelta(days=1)
    else:
        return 0
    streak = 0
    while cursor in dates:
        streak += 1
        cursor -= timedelta(days=1)
    return streak


def _streak_days(db: Session, user_id: int, today: date) -> int:
    """当前用户截至今天（或昨天）的连续学习天数。"""
    dates = set(
        db.scalars(
            select(StudyLog.study_date).where(
                StudyLog.user_id == user_id,
                StudyLog.duration_seconds > 0,
            )
        ).all()
    )
    return _streak_from_dates(dates, today)


# 刷题正确率榜的最低答题数，避免只答一两题就 100% 上榜
MIN_QUIZ_ANSWERS = 10


@router.get("/leaderboard", response_model=StudyLeaderboardOut)
def study_leaderboard(
    period: Literal["today", "week", "month", "all"] = Query(default="today"),
    metric: Literal["time", "streak", "documents", "quiz"] = Query(default="time"),
    limit: int = Query(default=20, ge=1, le=100),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> StudyLeaderboardOut:
    today = study_today()
    # 学习时长榜按周期统计；其余维度均使用累计数据
    if metric == "time":
        if period == "today":
            start = today
        elif period == "week":
            start = today - timedelta(days=today.weekday())
        elif period == "month":
            start = today.replace(day=1)
        else:
            start = None
    else:
        start = None
    filters = [] if start is None else [StudyLog.study_date >= start]

    period_stats = {
        int(uid): (int(seconds or 0), int(days or 0), int(docs or 0))
        for uid, seconds, days, docs in db.execute(
            select(
                StudyLog.user_id,
                func.sum(StudyLog.duration_seconds),
                func.count(func.distinct(StudyLog.study_date)),
                func.count(func.distinct(StudyLog.document_id)),
            )
            .where(*filters)
            .group_by(StudyLog.user_id)
        ).all()
    }
    note_counts = {
        int(uid): int(count or 0)
        for uid, count in db.execute(
            select(UserNote.user_id, func.count(UserNote.id)).group_by(UserNote.user_id)
        ).all()
    }
    completed_counts = {
        int(uid): int(count or 0)
        for uid, count in db.execute(
            select(UserDocumentProgress.user_id, func.count(UserDocumentProgress.id))
            .where(UserDocumentProgress.document_ratio >= COMPLETED_DOCUMENT_RATIO)
            .group_by(UserDocumentProgress.user_id)
        ).all()
    }
    quiz_stats = {
        int(uid): (int(answered or 0), int(correct or 0))
        for uid, answered, correct in db.execute(
            select(
                UserQuizAnswer.user_id,
                func.count(UserQuizAnswer.id),
                func.sum(case((UserQuizAnswer.is_correct.is_(True), 1), else_=0)),
            ).group_by(UserQuizAnswer.user_id)
        ).all()
    }
    dates_by_user: dict[int, set[date]] = {}
    for uid, study_date in db.execute(
        select(StudyLog.user_id, StudyLog.study_date).where(StudyLog.duration_seconds > 0)
    ).all():
        dates_by_user.setdefault(int(uid), set()).add(study_date)
    streak_map = {
        uid: _streak_from_dates(dates, today) for uid, dates in dates_by_user.items()
    }

    entries: list[dict] = []
    for member in db.scalars(select(User)).all():
        seconds, study_days, document_count = period_stats.get(member.id, (0, 0, 0))
        answered, correct = quiz_stats.get(member.id, (0, 0))
        entries.append(
            {
                "uid": member.id,
                "username": member.username,
                "goal": member.goal or "",
                "seconds": seconds,
                "study_days": study_days,
                "document_count": document_count,
                "note_count": note_counts.get(member.id, 0),
                "streak_days": streak_map.get(member.id, 0),
                "completed_document_count": completed_counts.get(member.id, 0),
                "quiz_answered": answered,
                "quiz_correct": correct,
                "quiz_accuracy": round(correct / answered, 4) if answered else 0.0,
            }
        )

    if metric == "streak":
        candidates = [item for item in entries if item["streak_days"] > 0]
        candidates.sort(key=lambda item: (-item["streak_days"], -item["seconds"], item["uid"]))
    elif metric == "documents":
        candidates = [item for item in entries if item["completed_document_count"] > 0]
        candidates.sort(
            key=lambda item: (
                -item["completed_document_count"],
                -item["seconds"],
                item["uid"],
            )
        )
    elif metric == "quiz":
        candidates = [
            item for item in entries if item["quiz_answered"] >= MIN_QUIZ_ANSWERS
        ]
        candidates.sort(
            key=lambda item: (-item["quiz_accuracy"], -item["quiz_answered"], item["uid"])
        )
    else:
        candidates = [item for item in entries if item["seconds"] > 0]
        candidates.sort(key=lambda item: (-item["seconds"], item["uid"]))

    items = [
        StudyLeaderboardItem(
            rank=index + 1,
            user_id=item["uid"],
            username=item["username"],
            goal=item["goal"],
            seconds=item["seconds"],
            study_days=item["study_days"],
            document_count=item["document_count"],
            note_count=item["note_count"],
            streak_days=item["streak_days"],
            completed_document_count=item["completed_document_count"],
            quiz_answered=item["quiz_answered"],
            quiz_correct=item["quiz_correct"],
            quiz_accuracy=item["quiz_accuracy"],
            is_me=item["uid"] == user.id,
        )
        for index, item in enumerate(candidates[:limit])
    ]
    mine = next((item for item in entries if item["uid"] == user.id), None)
    my_index = next(
        (index for index, item in enumerate(candidates) if item["uid"] == user.id), -1
    )
    mine = mine or {}
    return StudyLeaderboardOut(
        period=period,
        metric=metric,
        participant_count=len(candidates),
        items=items,
        my_seconds=mine.get("seconds", 0),
        my_rank=my_index + 1 if my_index >= 0 else None,
        my_study_days=mine.get("study_days", 0),
        my_document_count=mine.get("document_count", 0),
        my_streak_days=mine.get("streak_days", 0),
        my_note_count=mine.get("note_count", 0),
        my_completed_document_count=mine.get("completed_document_count", 0),
        my_quiz_answered=mine.get("quiz_answered", 0),
        my_quiz_correct=mine.get("quiz_correct", 0),
        my_quiz_accuracy=mine.get("quiz_accuracy", 0.0),
        my_goal=user.goal or "",
    )


@router.get("/home", response_model=StudyHomeOut)
def study_home(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> StudyHomeOut:
    """首页「继续学习」：优先回到上次未读完的文档，读完则顺延到下一篇未完成的学习内容。"""
    today = study_today()
    progress_rows = db.scalars(
        select(UserDocumentProgress)
        .where(UserDocumentProgress.user_id == user.id)
        .order_by(UserDocumentProgress.updated_at.desc(), UserDocumentProgress.id.desc())
    ).all()
    progress_by_doc = {row.document_id: row for row in progress_rows}
    learning_docs = list(
        db.scalars(
            select(Document)
            .where(Document.category == "learning")
            .order_by(Document.sort_order, Document.id)
        ).all()
    )
    learning_ids = {doc.id for doc in learning_docs}
    latest = progress_rows[0] if progress_rows else None

    target: Document | None = None
    if latest is not None:
        latest_doc = db.get(Document, latest.document_id)
        if latest_doc is not None:
            target = latest_doc
            # 上次读的是学习内容且已读完：按学习顺序找下一篇未完成的文档
            if float(latest.document_ratio) >= COMPLETED_DOCUMENT_RATIO and latest_doc.id in learning_ids:
                index = next(
                    (i for i, doc in enumerate(learning_docs) if doc.id == latest_doc.id), -1
                )
                if index >= 0:
                    candidates = learning_docs[index + 1 :] + learning_docs[:index]
                    for doc in candidates:
                        row = progress_by_doc.get(doc.id)
                        if row is None or float(row.document_ratio) < COMPLETED_DOCUMENT_RATIO:
                            target = doc
                            break
    if target is None and learning_docs:
        # 还没有阅读记录：从第一篇学习内容开始
        target = learning_docs[0]

    continue_document = None
    if target is not None:
        chapter = db.get(Chapter, target.chapter_id) if target.chapter_id is not None else None
        row = progress_by_doc.get(target.id)
        continue_document = StudyHomeDocument(
            document_id=target.id,
            title=target.title,
            day=target.day,
            chapter_code=chapter.code if chapter else None,
            chapter_title=chapter.title if chapter else None,
            section_id=row.section_id if row else None,
            document_ratio=min(1.0, max(0.0, float(row.document_ratio))) if row else 0.0,
            updated_at=row.updated_at if row else None,
        )

    completed_count = sum(
        1
        for doc in learning_docs
        if doc.id in progress_by_doc
        and float(progress_by_doc[doc.id].document_ratio) >= COMPLETED_DOCUMENT_RATIO
    )
    started_count = sum(1 for doc in learning_docs if doc.id in progress_by_doc)
    return StudyHomeOut(
        continue_document=continue_document,
        learning_document_count=len(learning_docs),
        started_document_count=started_count,
        completed_document_count=completed_count,
        today_seconds=_sum_seconds(db, StudyLog.user_id == user.id, StudyLog.study_date == today),
        total_seconds=_sum_seconds(db, StudyLog.user_id == user.id),
        streak_days=_streak_days(db, user.id, today),
    )
