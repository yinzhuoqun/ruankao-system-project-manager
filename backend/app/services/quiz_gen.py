"""模考题库的 AI 扩充：基于教材正文生成单选题，并做结构校验与去重。"""

import hashlib
import json
import logging
import random
import re
from difflib import SequenceMatcher

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.models import Chapter, Document, QuizQuestion, Section
from app.services.ai_usage import record_ai_usage
from app.services.llm import complete_chat
from app.services.quiz_bank import stem_hash

logger = logging.getLogger(__name__)

MIN_SOURCE_CHARS = 400
MAX_SOURCE_CHARS = 3200
MIN_STEM_CHARS = 8
MIN_ANALYSIS_CHARS = 5
SIMILARITY_THRESHOLD = 0.82

SYSTEM_PROMPT = (
    "你是软考高级信息系统项目管理师的命题老师。"
    "你只根据用户提供的教材原文命题，不编造原文以外的知识。"
    "只输出 JSON 数组，不要输出解释、编号或 Markdown 代码块。"
)


def _user_prompt(
    section: Section, chapter: Chapter | None, count: int, existing_stems: list[str]
) -> str:
    existing = "\n".join(f"- {stem[:80]}" for stem in existing_stems[:15])
    chapter_label = f"{chapter.code} {chapter.title}" if chapter else "综合"
    return (
        f"请根据下面的教材原文，命制 {count} 道单项选择题。\n"
        "要求：\n"
        "1. 每题必须有 A、B、C、D 四个选项，有且仅有一个正确答案；\n"
        "2. 题干要完整表述，不得直接照抄原文已有练习；\n"
        "3. analysis 说明答题依据，引用原文要点；\n"
        "4. 输出 JSON 数组，每项格式："
        '{"stem": "题干", "options": {"A": "选项", "B": "选项", "C": "选项", "D": "选项"},'
        ' "answer": "A", "analysis": "解析"}。\n'
        f"章节：{chapter_label}；小节：{section.title or ''}\n"
        + (f"该小节已有题目（请勿重复或改写）：\n{existing}\n" if existing else "")
        + f"教材原文：\n{section.content_md[:MAX_SOURCE_CHARS]}"
    )


def _pick_source_section(
    db: Session, chapter_id: int | None
) -> tuple[Section, Document, Chapter | None] | None:
    """优先选择 AI 题目最少、正文足够长的小节作为出题来源。"""
    stmt = (
        select(Section, Document, Chapter)
        .join(Document, Document.id == Section.document_id)
        .outerjoin(Chapter, Chapter.id == Document.chapter_id)
        .where(Document.category == "learning")
    )
    if chapter_id is not None:
        stmt = stmt.where(Document.chapter_id == chapter_id)
    rows = [
        (section, document, chapter)
        for section, document, chapter in db.execute(
            stmt.order_by(Document.sort_order, Section.sort_order)
        ).all()
        if "【答案】" not in section.content_md
        and len(section.content_md.strip()) >= MIN_SOURCE_CHARS
    ]
    if not rows:
        return None
    counts = dict(
        db.execute(
            select(QuizQuestion.section_id, func.count(QuizQuestion.id))
            .where(QuizQuestion.source == "ai")
            .group_by(QuizQuestion.section_id)
        ).all()
    )
    lowest = min(counts.get(section.id, 0) for section, _, _ in rows)
    candidates = [row for row in rows if counts.get(row[0].id, 0) == lowest]
    return random.choice(candidates)


def _parse_json_items(text: str) -> list:
    cleaned = (text or "").strip()
    cleaned = re.sub(r"^```[a-zA-Z]*\s*", "", cleaned)
    cleaned = re.sub(r"\s*```$", "", cleaned)
    start = cleaned.find("[")
    end = cleaned.rfind("]")
    if start < 0 or end <= start:
        return []
    try:
        data = json.loads(cleaned[start : end + 1])
    except json.JSONDecodeError:
        return []
    return data if isinstance(data, list) else []


def _normalize_options(raw: object) -> dict[str, str] | None:
    if not isinstance(raw, dict):
        return None
    options: dict[str, str] = {}
    for key, value in raw.items():
        letter = str(key).strip().upper()
        text = value.strip() if isinstance(value, str) else ""
        if letter in {"A", "B", "C", "D"} and text:
            options[letter] = text
    return options if len(options) == 4 else None


async def generate_quiz_questions(
    db: Session, user_id: int, chapter_code: str | None, count: int, auto: bool = False
) -> tuple[int, int]:
    """生成并入库一批题目，返回（新增数，丢弃数）；auto 为自动补齐时 created_by 置空。"""
    chapter: Chapter | None = None
    chapter_id: int | None = None
    if chapter_code:
        chapter = db.scalar(select(Chapter).where(Chapter.code == chapter_code))
        if chapter is None:
            raise ValueError("章节不存在")
        chapter_id = chapter.id

    picked = _pick_source_section(db, chapter_id)
    if picked is None:
        raise ValueError("没有足够的正文内容可用于 AI 出题")
    section, document, chapter_row = picked

    existing_stems = list(
        db.scalars(select(QuizQuestion.stem).where(QuizQuestion.section_id == section.id)).all()
    )
    existing_hashes = set(db.scalars(select(QuizQuestion.content_hash)).all())

    content = await complete_chat(
        [
            {"role": "system", "content": SYSTEM_PROMPT},
            {
                "role": "user",
                "content": _user_prompt(section, chapter_row, count, existing_stems),
            },
        ],
        temperature=0.7,
        max_tokens=1800,
    )
    raw_items = _parse_json_items(content)

    created = 0
    skipped = 0
    seen_hashes: set[str] = set()
    for item in raw_items:
        if not isinstance(item, dict):
            skipped += 1
            continue
        stem = str(item.get("stem") or "").strip()
        options = _normalize_options(item.get("options"))
        answer = str(item.get("answer") or "").strip().upper()[:1]
        analysis = str(item.get("analysis") or "").strip()
        if (
            len(stem) < MIN_STEM_CHARS
            or options is None
            or answer not in options
            or len(analysis) < MIN_ANALYSIS_CHARS
        ):
            skipped += 1
            continue
        content_hash = stem_hash(stem)
        if content_hash in existing_hashes or content_hash in seen_hashes:
            skipped += 1
            continue
        if any(
            SequenceMatcher(None, stem, other).ratio() >= SIMILARITY_THRESHOLD
            for other in existing_stems
        ):
            skipped += 1
            continue
        uid = "ai" + hashlib.sha1(
            f"{document.id}:{content_hash}".encode("utf-8")
        ).hexdigest()[:20]
        db.add(
            QuizQuestion(
                uid=uid,
                source="ai",
                document_id=document.id,
                section_id=section.id,
                chapter_id=document.chapter_id,
                number=None,
                stem=stem,
                options=options,
                answer=answer,
                analysis=analysis[:4000],
                content_hash=content_hash,
                model=settings.llm_model or None,
                created_by=None if auto else user_id,
            )
        )
        seen_hashes.add(content_hash)
        existing_hashes.add(content_hash)
        existing_stems.append(stem)
        created += 1

    record_ai_usage(
        db,
        user_id,
        "quiz_generate",
        settings.llm_model or None,
        f"chapter={chapter.code if chapter else 'all'} created={created}",
    )
    db.commit()
    return created, skipped
