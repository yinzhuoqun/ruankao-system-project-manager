"""章节练习在线答题与错题本。"""

import random

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import insert, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.db.models import (
    Chapter,
    Document,
    Section,
    User,
    UserQuizAnswer,
    utcnow,
)
from app.schemas.quiz import (
    MockAnswerIn,
    MockQuestionOut,
    MockResultQuestion,
    MockStartIn,
    MockStartOut,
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
from app.services.quiz import ParsedQuestion, parse_questions, question_uid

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
            matched.append(item)
        if not matched:
            continue
        chapter = chapters.get(document.chapter_id) if document.chapter_id is not None else None
        groups.append(
            WrongQuestionGroup(
                document_id=doc_id,
                document_title=document.title,
                day=document.day,
                chapter_code=chapter.code if chapter else None,
                chapter_title=chapter.title if chapter else None,
                questions=matched,
            )
        )
        total += len(matched)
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


def _collect_question_pool(
    db: Session, chapter_id: int | None
) -> list[tuple[Section, Document, Chapter | None, ParsedQuestion]]:
    """汇总学习内容练习小节里的全部单选题，作为模考题库。"""
    stmt = (
        select(Section, Document, Chapter)
        .join(Document, Document.id == Section.document_id)
        .outerjoin(Chapter, Chapter.id == Document.chapter_id)
        .where(Document.category == "learning")
    )
    if chapter_id is not None:
        stmt = stmt.where(Document.chapter_id == chapter_id)
    rows = db.execute(stmt.order_by(Document.sort_order, Section.sort_order, Section.id)).all()
    pool: list[tuple[Section, Document, Chapter | None, ParsedQuestion]] = []
    for section, document, chapter in rows:
        if "【答案】" not in section.content_md:
            continue
        for question in parse_questions(section.content_md):
            pool.append((section, document, chapter, question))
    return pool


@router.post("/mock/start", response_model=MockStartOut)
def start_mock_exam(
    payload: MockStartIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MockStartOut:
    """随机组卷：按章节范围从题库抽题，不返回答案。"""
    chapter_id: int | None = None
    if payload.chapter_code:
        chapter = db.scalar(select(Chapter).where(Chapter.code == payload.chapter_code))
        if chapter is None:
            raise HTTPException(status_code=404, detail="章节不存在")
        chapter_id = chapter.id
    pool = _collect_question_pool(db, chapter_id)
    if not pool:
        raise HTTPException(status_code=400, detail="题库暂无可用题目")
    picked = random.sample(pool, min(payload.count, len(pool)))
    questions = [
        MockQuestionOut(
            uid=question_uid(document.id, question.number, question.stem),
            section_id=section.id,
            number=question.number,
            stem=question.stem,
            options=[
                QuizOptionOut(key=key, text=text)
                for key, text in sorted(question.options.items())
            ],
            document_title=document.title,
            chapter_code=chapter.code if chapter else None,
            chapter_title=chapter.title if chapter else None,
        )
        for section, document, chapter, question in picked
    ]
    return MockStartOut(
        questions=questions,
        duration_seconds=len(questions) * MOCK_SECONDS_PER_QUESTION,
    )


@router.post("/mock/submit", response_model=MockSubmitOut)
def submit_mock_exam(
    payload: MockSubmitIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MockSubmitOut:
    """统一判分：返回得分与逐题解析，错题自动进入错题本。"""
    if not payload.answers:
        raise HTTPException(status_code=400, detail="没有可提交的答案")
    now = utcnow()
    # 批量加载涉及的小节 / 文档 / 章节，避免按题逐条查询
    section_ids = {answer.section_id for answer in payload.answers}
    sections = {
        section.id: section
        for section in db.scalars(select(Section).where(Section.id.in_(section_ids))).all()
    }
    document_ids = {section.document_id for section in sections.values()}
    documents = {
        document.id: document
        for document in db.scalars(
            select(Document).where(Document.id.in_(document_ids))
        ).all()
    } if document_ids else {}
    chapter_ids = {
        document.chapter_id
        for document in documents.values()
        if document.chapter_id is not None
    }
    chapters = {
        chapter.id: chapter
        for chapter in db.scalars(select(Chapter).where(Chapter.id.in_(chapter_ids))).all()
    } if chapter_ids else {}
    question_maps = {
        section_id: {question.number: question for question in parse_questions(section.content_md)}
        for section_id, section in sections.items()
    }

    graded: list[tuple] = []
    uids: list[str] = []
    for answer in payload.answers:
        section = sections.get(answer.section_id)
        if section is None:
            continue
        document = documents.get(section.document_id)
        if document is None:
            continue
        question = question_maps.get(section.id, {}).get(answer.number)
        if question is None:
            continue
        selected = (answer.selected or "").strip().upper() or None
        if selected and selected not in question.options:
            selected = None
        uid = question_uid(document.id, question.number, question.stem)
        graded.append((section, document, question, selected, uid))
        if selected:
            uids.append(uid)

    # 一次取出已存在的作答记录，后面统一更新或新增
    existing: dict[str, UserQuizAnswer] = {}
    if uids:
        existing = {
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
    for section, document, question, selected, uid in graded:
        correct = selected == question.answer
        if correct:
            correct_count += 1
        if selected:
            row = existing.get(uid)
            if row is None:
                new_rows.append(
                    {
                        "user_id": user.id,
                        "question_uid": uid,
                        "document_id": document.id,
                        "selected": selected,
                        "is_correct": correct,
                        "answered_at": now,
                    }
                )
            else:
                row.selected = selected
                row.is_correct = correct
                row.answered_at = now
        chapter = (
            chapters.get(document.chapter_id) if document.chapter_id is not None else None
        )
        results.append(
            MockResultQuestion(
                uid=uid,
                section_id=section.id,
                number=question.number,
                stem=question.stem,
                options=[
                    QuizOptionOut(key=key, text=text)
                    for key, text in sorted(question.options.items())
                ],
                document_title=document.title,
                chapter_code=chapter.code if chapter else None,
                chapter_title=chapter.title if chapter else None,
                answer=question.answer,
                analysis=question.analysis,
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
