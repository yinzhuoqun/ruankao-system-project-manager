"""模考题库：教材解析题同步入库与题库统计。"""

import hashlib
import re

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import Chapter, Document, QuizQuestion, Section
from app.services.quiz import ParsedQuestion, parse_questions, question_uid


def normalize_stem(stem: str) -> str:
    return re.sub(r"[\s*_`#]+", "", stem or "")


def stem_hash(stem: str) -> str:
    return hashlib.sha1(normalize_stem(stem).encode("utf-8")).hexdigest()


def collect_question_pool(
    db: Session, chapter_id: int | None = None
) -> list[tuple[Section, Document, Chapter | None, ParsedQuestion]]:
    """解析学习内容练习小节中的全部单选题。"""
    stmt = (
        select(Section, Document, Chapter)
        .join(Document, Document.id == Section.document_id)
        .outerjoin(Chapter, Chapter.id == Document.chapter_id)
        .where(Document.category == "learning")
    )
    if chapter_id is not None:
        stmt = stmt.where(Document.chapter_id == chapter_id)
    rows = db.execute(
        stmt.order_by(Document.sort_order, Section.sort_order, Section.id)
    ).all()
    pool: list[tuple[Section, Document, Chapter | None, ParsedQuestion]] = []
    for section, document, chapter in rows:
        if "【答案】" not in section.content_md:
            continue
        for question in parse_questions(section.content_md):
            pool.append((section, document, chapter, question))
    return pool


def bank_count(db: Session, chapter_id: int | None = None) -> int:
    stmt = select(func.count(QuizQuestion.id))
    if chapter_id is not None:
        stmt = stmt.where(QuizQuestion.chapter_id == chapter_id)
    return int(db.scalar(stmt) or 0)


def sync_digest_questions(db: Session) -> dict[str, int]:
    """把教材练习题目同步进题库：新增 / 更新 / 删除失效题目。"""
    pool = collect_question_pool(db, None)
    desired: dict[str, dict] = {}
    for section, document, chapter, question in pool:
        uid = question_uid(document.id, question.number, question.stem)
        desired[uid] = {
            "uid": uid,
            "source": "digest",
            "document_id": document.id,
            "section_id": section.id,
            "chapter_id": document.chapter_id,
            "number": question.number,
            "stem": question.stem,
            "options": dict(sorted(question.options.items())),
            "answer": question.answer,
            "analysis": question.analysis,
            "content_hash": stem_hash(question.stem),
        }
    existing = {
        row.uid: row
        for row in db.scalars(select(QuizQuestion).where(QuizQuestion.source == "digest")).all()
    }
    created = updated = 0
    for uid, data in desired.items():
        row = existing.pop(uid, None)
        if row is None:
            db.add(QuizQuestion(**data))
            created += 1
            continue
        if (
            row.stem != data["stem"]
            or row.options != data["options"]
            or row.answer != data["answer"]
            or row.analysis != data["analysis"]
            or row.section_id != data["section_id"]
            or row.number != data["number"]
            or row.chapter_id != data["chapter_id"]
        ):
            row.stem = data["stem"]
            row.options = data["options"]
            row.answer = data["answer"]
            row.analysis = data["analysis"]
            row.section_id = data["section_id"]
            row.number = data["number"]
            row.chapter_id = data["chapter_id"]
            row.document_id = data["document_id"]
            row.content_hash = data["content_hash"]
            updated += 1
    # 教材中已删除或改写掉的旧题
    removed = 0
    for stale in existing.values():
        db.delete(stale)
        removed += 1
    db.commit()
    return {"created": created, "updated": updated, "removed": removed}
