from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user_optional, get_db
from app.api.documents import COMPLETED_DOCUMENT_RATIO, document_summaries
from app.db.models import Chapter, Document, Section, User, UserDocumentProgress
from app.schemas.knowledge import (
    ChapterCard,
    ChapterDetail,
    ChaptersResponse,
    PartGroup,
)

router = APIRouter(prefix="/chapters", tags=["chapters"])


def _chapter_cards(db: Session, user_id: int | None) -> list[ChapterCard]:
    chapters = db.scalars(select(Chapter).order_by(Chapter.sort_order, Chapter.id)).all()
    learning_docs = db.scalars(
        select(Document)
        .where(Document.category == "learning", Document.chapter_id.is_not(None))
        .order_by(Document.sort_order, Document.id)
    ).all()
    primary_docs: dict[int, Document] = {}
    doc_counts: dict[int, int] = {}
    chapter_docs: dict[int, list[Document]] = {}
    for doc in learning_docs:
        if doc.chapter_id is None:
            continue
        doc_counts[doc.chapter_id] = doc_counts.get(doc.chapter_id, 0) + 1
        primary_docs.setdefault(doc.chapter_id, doc)
        chapter_docs.setdefault(doc.chapter_id, []).append(doc)
    learning_ids = [doc.id for doc in learning_docs]
    progresses: dict[int, float] = {}
    if learning_ids and user_id is not None:
        progresses = dict(
            db.execute(
                select(UserDocumentProgress.document_id, UserDocumentProgress.document_ratio)
                .where(
                    UserDocumentProgress.user_id == user_id,
                    UserDocumentProgress.document_id.in_(learning_ids),
                )
            ).all()
        )
    section_counts = dict(
        db.execute(
            select(Document.chapter_id, func.count(Section.id))
            .join(Document, Document.id == Section.document_id)
            .where(Document.category == "learning", Document.chapter_id.is_not(None))
            .group_by(Document.chapter_id)
        ).all()
    )
    result: list[ChapterCard] = []
    for ch in chapters:
        primary = primary_docs.get(ch.id)
        docs = chapter_docs.get(ch.id, [])
        ratios = [
            min(1.0, max(0.0, float(progresses.get(doc.id, 0.0))))
            for doc in docs
        ]
        progress_ratio = round(sum(ratios) / len(ratios), 4) if ratios else 0.0
        result.append(
            ChapterCard(
                id=ch.id,
                code=ch.code,
                title=ch.title,
                importance=ch.importance,
                day_from=ch.day_from,
                day_to=ch.day_to,
                document_count=int(doc_counts.get(ch.id, 0)),
                section_count=int(section_counts.get(ch.id, 0)),
                document_id=primary.id if primary else None,
                document_title=primary.title if primary else None,
                progress_ratio=progress_ratio,
                completed=bool(ratios) and all(r >= COMPLETED_DOCUMENT_RATIO for r in ratios),
            )
        )
    return result


@router.get("", response_model=ChaptersResponse)
def list_chapters(
    user: User | None = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
) -> ChaptersResponse:
    chapters = db.scalars(select(Chapter).order_by(Chapter.sort_order, Chapter.id)).all()
    cards = {card.id: card for card in _chapter_cards(db, user.id if user else None)}
    parts: list[PartGroup] = []
    part_index: dict[str, PartGroup] = {}
    for ch in chapters:
        group = part_index.get(ch.part)
        if group is None:
            group = PartGroup(name=ch.part, chapters=[])
            part_index[ch.part] = group
            parts.append(group)
        group.chapters.append(cards[ch.id])
    return ChaptersResponse(parts=parts)


@router.get("/{code}", response_model=ChapterDetail)
def get_chapter(
    code: str,
    user: User | None = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
) -> ChapterDetail:
    chapter = db.scalar(select(Chapter).where(Chapter.code == code))
    if chapter is None:
        raise HTTPException(status_code=404, detail="章节不存在")
    card = next(
        (c for c in _chapter_cards(db, user.id if user else None) if c.id == chapter.id), None
    )
    if card is None:
        raise HTTPException(status_code=404, detail="章节不存在")
    docs = db.scalars(
        select(Document)
        .where(Document.chapter_id == chapter.id, Document.category == "learning")
        .order_by(Document.sort_order, Document.id)
    ).all()
    return ChapterDetail(
        chapter=card,
        part=chapter.part,
        summary_md=chapter.summary_md,
        documents=document_summaries(db, list(docs)),
    )
