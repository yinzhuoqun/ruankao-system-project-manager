"""章节练习在线答题、错题本与模考。"""

import logging
import random
from datetime import timedelta

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from sqlalchemy import func, insert, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import ensure_ai_enabled, get_current_user, get_db
from app.core.config import settings
from app.db.base import SessionLocal
from app.db.models import (
    Chapter,
    Document,
    QuizQuestion,
    Section,
    User,
    UserQuizAnswer,
    utcnow,
)
from app.schemas.quiz import (
    MockGenerateIn,
    MockGenerateOut,
    MockQuestionOut,
    MockResultQuestion,
    MockStartIn,
    MockStartOut,
    MockStatsOut,
    MockSubmitIn,
    MockSubmitOut,
    QuizAnswerIn,
    QuizAnswerOut,
    QuizOptionOut,
    QuizQuestionOut,
    QuizSectionOut,
    WrongBookOut,
    WrongQuestionGroup,
)
from app.services.llm import LLMError
from app.services.quiz import ParsedQuestion, parse_questions, question_uid
from app.services.quiz_bank import bank_count, sync_digest_questions
from app.services.quiz_gen import generate_quiz_questions

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/quiz", tags=["quiz"])

# 模考建议时长：每道单选题 90 秒
MOCK_SECONDS_PER_QUESTION = 90


def _build_question(
    document_id: int,
    section_id: int,
    question: ParsedQuestion,
    row: UserQuizAnswer | None = None,
) -> QuizQuestionOut:
    return QuizQuestionOut(
        uid=question_uid(document_id, question.number, question.stem),
        section_id=section_id,
        number=question.number,
        stem=question.stem,
        options=[
            QuizOptionOut(key=key, text=text)
            for key, text in sorted(question.options.items())
        ],
        answer=question.answer,
        analysis=question.analysis,
        my_answer=row.selected if row else None,
        my_correct=bool(row.is_correct) if row else None,
    )


@router.get("/section/{section_id}", response_model=QuizSectionOut)
def get_quiz_section(
    section_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> QuizSectionOut:
    """获取小节内的练习题，并带上当前用户已有的作答记录。"""
    section = db.get(Section, section_id)
    if section is None:
        raise HTTPException(status_code=404, detail="小节不存在")
    document = db.get(Document, section.document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="文档不存在")
    questions = parse_questions(section.content_md)
    uids = [question_uid(document.id, q.number, q.stem) for q in questions]
    answers: dict[str, UserQuizAnswer] = {}
    if uids:
        rows = db.scalars(
            select(UserQuizAnswer).where(
                UserQuizAnswer.user_id == user.id,
                UserQuizAnswer.question_uid.in_(uids),
            )
        ).all()
        answers = {row.question_uid: row for row in rows}
    return QuizSectionOut(
        section_id=section.id,
        document_id=document.id,
        document_title=document.title,
        title=section.title or "练习题",
        questions=[
            _build_question(document.id, section.id, q, answers.get(uid))
            for q, uid in zip(questions, uids)
        ],
    )


@router.post("/answer", response_model=QuizAnswerOut)
def answer_quiz_question(
    payload: QuizAnswerIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> QuizAnswerOut:
    """提交一道题的答案：服务端判分并记录最近作答结果（答错进入错题本）。"""
    section = db.get(Section, payload.section_id)
    if section is None:
        raise HTTPException(status_code=404, detail="小节不存在")
    document = db.get(Document, section.document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="文档不存在")
    question = next(
        (q for q in parse_questions(section.content_md) if q.number == payload.number),
        None,
    )
    if question is None:
        raise HTTPException(status_code=404, detail="题目不存在")
    selected = payload.selected.strip().upper()
    if selected not in question.options:
        raise HTTPException(status_code=400, detail="选项不存在")

    uid = question_uid(document.id, question.number, question.stem)
    correct = selected == question.answer
    now = utcnow()

    def _upsert() -> None:
        row = db.scalar(
            select(UserQuizAnswer).where(
                UserQuizAnswer.user_id == user.id,
                UserQuizAnswer.question_uid == uid,
            )
        )
        if row is None:
            db.add(
                UserQuizAnswer(
                    user_id=user.id,
                    question_uid=uid,
                    document_id=document.id,
                    selected=selected,
                    is_correct=correct,
                    answered_at=now,
                )
            )
        else:
            row.selected = selected
            row.is_correct = correct
            row.answered_at = now
        db.commit()

    try:
        _upsert()
    except IntegrityError:
        db.rollback()
        _upsert()

    return QuizAnswerOut(
        uid=uid,
        correct=correct,
        answer=question.answer,
        analysis=question.analysis,
        my_answer=selected,
        my_correct=correct,
    )


@router.get("/wrong-book", response_model=WrongBookOut)
def get_wrong_book(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> WrongBookOut:
    """错题本：列出当前用户答错且尚未答对的题目，按文档分组。"""
    rows = db.scalars(
        select(UserQuizAnswer)
        .where(
            UserQuizAnswer.user_id == user.id,
            UserQuizAnswer.is_correct.is_(False),
        )
        .order_by(UserQuizAnswer.answered_at.desc(), UserQuizAnswer.id.desc())
    ).all()
    if not rows:
        return WrongBookOut(total=0, groups=[])

    rows_by_doc: dict[int, list[UserQuizAnswer]] = {}
    for row in rows:
        rows_by_doc.setdefault(row.document_id, []).append(row)

    documents = {
        doc.id: doc
        for doc in db.scalars(
            select(Document).where(Document.id.in_(list(rows_by_doc)))
        ).all()
    }
    chapter_ids = {doc.chapter_id for doc in documents.values() if doc.chapter_id is not None}
    chapters: dict[int, Chapter] = {}
    if chapter_ids:
        chapters = {
            ch.id: ch
            for ch in db.scalars(select(Chapter).where(Chapter.id.in_(chapter_ids))).all()
        }
    # 一次取出所有相关文档的小节，避免按文档逐个查询
    sections_by_doc: dict[int, list[Section]] = {}
    for section in db.scalars(
        select(Section)
        .where(Section.document_id.in_(list(rows_by_doc)))
        .order_by(Section.document_id, Section.sort_order, Section.id)
    ).all():
        sections_by_doc.setdefault(section.document_id, []).append(section)

    groups: list[WrongQuestionGroup] = []
    group_by_doc: dict[int, WrongQuestionGroup] = {}
    handled: set[str] = set()
    total = 0
    for doc_id, doc_rows in rows_by_doc.items():
        document = documents.get(doc_id)
        if document is None:
            continue
        sections = sections_by_doc.get(doc_id, [])
        question_map: dict[str, QuizQuestionOut] = {}
        for section in sections:
            if "【答案】" not in section.content_md:
                continue
            for q in parse_questions(section.content_md):
                uid = question_uid(doc_id, q.number, q.stem)
                question_map[uid] = _build_question(doc_id, section.id, q)
        matched: list[QuizQuestionOut] = []
        seen: set[str] = set()
        for row in doc_rows:
            item = question_map.get(row.question_uid)
            if item is None or row.question_uid in seen:
                continue
            seen.add(row.question_uid)
            handled.add(row.question_uid)
            matched.append(item)
        if not matched:
            continue
        chapter = chapters.get(document.chapter_id) if document.chapter_id is not None else None
        group = WrongQuestionGroup(
            document_id=doc_id,
            document_title=document.title,
            day=document.day,
            chapter_code=chapter.code if chapter else None,
            chapter_title=chapter.title if chapter else None,
            questions=matched,
        )
        groups.append(group)
        group_by_doc[doc_id] = group
        total += len(matched)

    # AI 扩充题不在教材练习解析结果中，从题库补充
    remaining = [row for row in rows if row.question_uid not in handled]
    if remaining:
        bank_rows = db.scalars(
            select(QuizQuestion).where(
                QuizQuestion.uid.in_([row.question_uid for row in remaining])
            )
        ).all()
        for bank_row in bank_rows:
            document = documents.get(bank_row.document_id)
            if document is None:
                continue
            group = group_by_doc.get(bank_row.document_id)
            if group is None:
                chapter = (
                    chapters.get(document.chapter_id)
                    if document.chapter_id is not None
                    else None
                )
                group = WrongQuestionGroup(
                    document_id=document.id,
                    document_title=document.title,
                    day=document.day,
                    chapter_code=chapter.code if chapter else None,
                    chapter_title=chapter.title if chapter else None,
                    questions=[],
                )
                groups.append(group)
                group_by_doc[document.id] = group
            group.questions.append(
                QuizQuestionOut(
                    uid=bank_row.uid,
                    section_id=bank_row.section_id,
                    number=bank_row.number or 0,
                    stem=bank_row.stem,
                    options=[
                        QuizOptionOut(key=key, text=text)
                        for key, text in sorted((bank_row.options or {}).items())
                    ],
                    answer=bank_row.answer,
                    analysis=bank_row.analysis,
                )
            )
            total += 1
    return WrongBookOut(total=total, groups=groups)


@router.delete("/wrong-book/{question_uid}")
def remove_wrong_question(
    question_uid: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """把题目移出错题本（视为已掌握）。"""
    row = db.scalar(
        select(UserQuizAnswer).where(
            UserQuizAnswer.user_id == user.id,
            UserQuizAnswer.question_uid == question_uid,
        )
    )
    if row is not None:
        db.delete(row)
        db.commit()
    return {"ok": True}


async def _auto_generate_questions(user_id: int, chapter_code: str | None) -> None:
    """模考开考后按需在后台扩充题库；有限频与全站日限额。"""
    db = SessionLocal()
    try:
        chapter = (
            db.scalar(select(Chapter).where(Chapter.code == chapter_code))
            if chapter_code
            else None
        )
        chapter_id = chapter.id if chapter is not None else None
        since = utcnow() - timedelta(minutes=settings.quiz_ai_auto_cooldown_minutes)
        recent_stmt = select(func.count(QuizQuestion.id)).where(
            QuizQuestion.source == "ai",
            QuizQuestion.created_by.is_(None),
            QuizQuestion.created_at >= since,
        )
        if chapter_id is not None:
            recent_stmt = recent_stmt.where(QuizQuestion.chapter_id == chapter_id)
        if int(db.scalar(recent_stmt) or 0) > 0:
            return
        day_since = utcnow() - timedelta(hours=24)
        day_used = int(
            db.scalar(
                select(func.count(QuizQuestion.id)).where(
                    QuizQuestion.source == "ai",
                    QuizQuestion.created_by.is_(None),
                    QuizQuestion.created_at >= day_since,
                )
            )
            or 0
        )
        if day_used >= settings.quiz_ai_auto_daily_limit:
            return
        await generate_quiz_questions(
            db, user_id, chapter_code, settings.quiz_ai_batch_size, auto=True
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("模考题库自动扩充失败：%s", exc)
    finally:
        db.close()


@router.get("/questions/stats", response_model=MockStatsOut)
def mock_question_stats(
    chapter_code: str | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MockStatsOut:
    """当前范围的题库构成：教材题与 AI 题各有多少。"""
    chapter_id: int | None = None
    if chapter_code:
        chapter = db.scalar(select(Chapter).where(Chapter.code == chapter_code))
        if chapter is None:
            raise HTTPException(status_code=404, detail="章节不存在")
        chapter_id = chapter.id
    stmt = select(QuizQuestion.source, func.count(QuizQuestion.id)).group_by(
        QuizQuestion.source
    )
    if chapter_id is not None:
        stmt = stmt.where(QuizQuestion.chapter_id == chapter_id)
    counts = {source: int(count) for source, count in db.execute(stmt).all()}
    digest = counts.get("digest", 0)
    ai = counts.get("ai", 0)
    return MockStatsOut(digest=digest, ai=ai, total=digest + ai)


@router.post("/mock/start", response_model=MockStartOut)
def start_mock_exam(
    payload: MockStartIn,
    background_tasks: BackgroundTasks,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MockStartOut:
    """随机组卷：从题库随机抽题，不返回答案。"""
    chapter_id: int | None = None
    if payload.chapter_code:
        chapter = db.scalar(select(Chapter).where(Chapter.code == payload.chapter_code))
        if chapter is None:
            raise HTTPException(status_code=404, detail="章节不存在")
        chapter_id = chapter.id
    # 首次使用或题库为空时，先把教材练习题目同步入库
    if bank_count(db) == 0:
        sync_digest_questions(db)

    stmt = (
        select(QuizQuestion, Document.title, Chapter.code, Chapter.title)
        .join(Document, Document.id == QuizQuestion.document_id)
        .outerjoin(Chapter, Chapter.id == QuizQuestion.chapter_id)
    )
    if chapter_id is not None:
        stmt = stmt.where(QuizQuestion.chapter_id == chapter_id)
    rows = db.execute(stmt.order_by(QuizQuestion.id)).all()
    if not rows:
        raise HTTPException(status_code=400, detail="该范围题库暂无可用题目")

    # 组卷配额：有 AI 题时按比例保留名额，保证 AI 题能进入试卷
    ai_rows = [row for row in rows if row[0].source == "ai"]
    digest_rows = [row for row in rows if row[0].source != "ai"]
    total_wanted = min(payload.count, len(rows))
    ai_target = 0
    if ai_rows:
        ai_target = min(len(ai_rows), max(1, round(total_wanted * settings.quiz_ai_sample_ratio)))
    digest_target = min(len(digest_rows), total_wanted - ai_target)
    ai_target = min(len(ai_rows), total_wanted - digest_target)
    picked = random.sample(ai_rows, ai_target) + random.sample(digest_rows, digest_target)
    random.shuffle(picked)
    questions = [
        MockQuestionOut(
            uid=row.uid,
            section_id=row.section_id,
            number=row.number or 0,
            stem=row.stem,
            options=[
                QuizOptionOut(key=key, text=text)
                for key, text in sorted((row.options or {}).items())
            ],
            document_title=document_title,
            chapter_code=chapter_code,
            chapter_title=chapter_title,
            source=row.source,
        )
        for row, document_title, chapter_code, chapter_title in picked
    ]
    # 章节题量偏少时，开考后在后台自动扩充一批，不影响本次考试
    if (
        chapter_id is not None
        and settings.llm_ready
        and len(rows) < settings.quiz_ai_min_pool
    ):
        background_tasks.add_task(_auto_generate_questions, user.id, payload.chapter_code)
    return MockStartOut(
        questions=questions,
        duration_seconds=len(questions) * MOCK_SECONDS_PER_QUESTION,
    )


@router.post("/questions/generate", response_model=MockGenerateOut)
async def generate_mock_questions(
    payload: MockGenerateIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MockGenerateOut:
    """手动扩充题库：基于教材正文生成一批新题，校验通过后直接可用。"""
    ensure_ai_enabled(user)
    if not settings.llm_ready:
        raise HTTPException(status_code=400, detail="尚未配置大模型，无法生成题目")
    since = utcnow() - timedelta(hours=24)
    used = int(
        db.scalar(
            select(func.count(QuizQuestion.id)).where(
                QuizQuestion.source == "ai",
                QuizQuestion.created_by == user.id,
                QuizQuestion.created_at >= since,
            )
        )
        or 0
    )
    if used >= settings.quiz_ai_daily_limit:
        raise HTTPException(status_code=429, detail="今日 AI 扩充额度已用完，请明天再试")
    try:
        created, skipped = await generate_quiz_questions(
            db, user.id, payload.chapter_code, settings.quiz_ai_batch_size
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except LLMError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    return MockGenerateOut(created=created, skipped=skipped)


@router.post("/mock/submit", response_model=MockSubmitOut)
def submit_mock_exam(
    payload: MockSubmitIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MockSubmitOut:
    """统一判分：按题库中的正确答案评分，返回得分与逐题解析，错题自动进入错题本。"""
    if not payload.answers:
        raise HTTPException(status_code=400, detail="没有可提交的答案")
    now = utcnow()
    uids = [answer.uid for answer in payload.answers]
    rows = {
        row.uid: row
        for row in db.scalars(select(QuizQuestion).where(QuizQuestion.uid.in_(uids))).all()
    }
    if not rows:
        raise HTTPException(status_code=400, detail="题目不存在或题库已更新，请重新开始模考")

    document_ids = {row.document_id for row in rows.values()}
    documents = {
        document.id: document
        for document in db.scalars(
            select(Document).where(Document.id.in_(document_ids))
        ).all()
    }
    chapter_ids = {
        document.chapter_id
        for document in documents.values()
        if document.chapter_id is not None
    }
    chapters = {
        chapter.id: chapter
        for chapter in db.scalars(select(Chapter).where(Chapter.id.in_(chapter_ids))).all()
    } if chapter_ids else {}
    existing: dict[str, UserQuizAnswer] = {
        row.question_uid: row
        for row in db.scalars(
            select(UserQuizAnswer).where(
                UserQuizAnswer.user_id == user.id,
                UserQuizAnswer.question_uid.in_(uids),
            )
        ).all()
    }

    results: list[MockResultQuestion] = []
    correct_count = 0
    new_rows: list[dict] = []
    for answer in payload.answers:
        row = rows.get(answer.uid)
        if row is None:
            continue
        options = row.options or {}
        selected = (answer.selected or "").strip().upper() or None
        if selected and selected not in options:
            selected = None
        correct = selected == row.answer
        if correct:
            correct_count += 1
        if selected:
            saved = existing.get(row.uid)
            if saved is None:
                new_rows.append(
                    {
                        "user_id": user.id,
                        "question_uid": row.uid,
                        "document_id": row.document_id,
                        "selected": selected,
                        "is_correct": correct,
                        "answered_at": now,
                    }
                )
            else:
                saved.selected = selected
                saved.is_correct = correct
                saved.answered_at = now
        document = documents.get(row.document_id)
        chapter = chapters.get(row.chapter_id) if row.chapter_id is not None else None
        results.append(
            MockResultQuestion(
                uid=row.uid,
                section_id=row.section_id,
                number=row.number or 0,
                stem=row.stem,
                options=[
                    QuizOptionOut(key=key, text=text)
                    for key, text in sorted(options.items())
                ],
                document_title=document.title if document is not None else "",
                chapter_code=chapter.code if chapter else None,
                chapter_title=chapter.title if chapter else None,
                source=row.source,
                answer=row.answer,
                analysis=row.analysis,
                selected=selected,
                correct=correct,
            )
        )
    # 新作答记录批量写入，避免逐题 INSERT
    if new_rows:
        db.execute(insert(UserQuizAnswer), new_rows)
    db.commit()
    total = len(results)
    score = round(correct_count / total * 100, 1) if total else 0.0
    return MockSubmitOut(
        total=total,
        correct_count=correct_count,
        score=score,
        duration_seconds=payload.duration_seconds,
        questions=results,
    )
