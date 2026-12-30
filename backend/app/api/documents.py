from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.db.models import Chapter, Document, Highlight, Section, User, UserDocumentProgress
from app.schemas.knowledge import (
    DocumentDetail,
    DocumentProgressIn,
    DocumentProgressOut,
    DocumentSummary,
    HighlightOut,
    SectionOut,
)

router = APIRouter(prefix="/documents", tags=["documents"])

# 文档阅读进度达到该比例即视为已读完
COMPLETED_DOCUMENT_RATIO = 0.95


def document_summaries(db: Session, docs: list[Document]) -> list[DocumentSummary]:
    if not docs:
        return []
    doc_ids = [doc.id for doc in docs]
    section_counts = dict(
        db.execute(
            select(Section.document_id, func.count(Section.id))
            .where(Section.document_id.in_(doc_ids))
            .group_by(Section.document_id)
        ).all()
    )
    chapter_ids = {doc.chapter_id for doc in docs if doc.chapter_id is not None}
    chapters: dict[int, Chapter] = {}
    if chapter_ids:
        chapters = {
            ch.id: ch
            for ch in db.scalars(select(Chapter).where(Chapter.id.in_(chapter_ids))).all()
        }
    result: list[DocumentSummary] = []
    for doc in docs:
        chapter = chapters.get(doc.chapter_id) if doc.chapter_id is not None else None
        result.append(
            DocumentSummary(
                id=doc.id,
                title=doc.title,
                category=doc.category,
                day=doc.day,
                chapter_id=doc.chapter_id,
                chapter_code=chapter.code if chapter else None,
                chapter_title=chapter.title if chapter else None,
                section_count=int(section_counts.get(doc.id, 0)),
                char_count=doc.char_count,
            )
        )
    return result


@router.get("", response_model=list[DocumentSummary])
def list_documents(
    category: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> list[DocumentSummary]:
    stmt = select(Document).order_by(Document.sort_order, Document.id)
    if category:
        stmt = stmt.where(Document.category == category)
    docs = db.scalars(stmt).all()
    return document_summaries(db, list(docs))


@router.get("/{document_id}", response_model=DocumentDetail)
def get_document(
    document_id: int,
    db: Session = Depends(get_db),
) -> DocumentDetail:
    doc = db.get(Document, document_id)
    if doc is None:
        raise HTTPException(status_code=404, detail="文档不存在")

    sections = db.scalars(
        select(Section)
        .where(Section.document_id == doc.id)
        .order_by(Section.sort_order, Section.id)
    ).all()
    highlights = db.scalars(
        select(Highlight)
        .where(Highlight.document_id == doc.id)
        .order_by(Highlight.sort_order, Highlight.id)
    ).all()

    siblings = db.scalars(
        select(Document)
        .where(Document.category == doc.category)
        .order_by(Document.sort_order, Document.id)
    ).all()
    sibling_ids = [item.id for item in siblings]
    index = sibling_ids.index(doc.id)
    prev_doc = siblings[index - 1] if index > 0 else None
    next_doc = siblings[index + 1] if index + 1 < len(siblings) else None
    # 一次统计当前文档与前后篇的摘要，避免重复查询小节数与章节信息
    related_docs = [doc]
    if prev_doc is not None:
        related_docs.append(prev_doc)
    if next_doc is not None:
        related_docs.append(next_doc)
    summary_map = {item.id: item for item in document_summaries(db, related_docs)}

    return DocumentDetail(
        document=summary_map[doc.id],
        intro_md=doc.intro_md,
        sections=[
            SectionOut(
                id=sec.id,
                parent_id=sec.parent_id,
                level=sec.level,
                title=sec.title,
                content_md=sec.content_md,
            )
            for sec in sections
        ],
        highlights=[
            HighlightOut(
                id=item.id,
                type=item.type,
                content=item.content,
                section_id=item.section_id,
                document_id=item.document_id,
                chapter_id=item.chapter_id,
            )
            for item in highlights
        ],
        prev_document=summary_map.get(prev_doc.id) if prev_doc is not None else None,
        next_document=summary_map.get(next_doc.id) if next_doc is not None else None,
    )


@router.get("/{document_id}/progress", response_model=DocumentProgressOut)
def get_document_progress(
    document_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DocumentProgressOut:
    if db.get(Document, document_id) is None:
        raise HTTPException(status_code=404, detail="文档不存在")
    row = db.scalar(
        select(UserDocumentProgress).where(
            UserDocumentProgress.user_id == user.id,
            UserDocumentProgress.document_id == document_id,
        )
    )
    if row is None:
        return DocumentProgressOut(document_id=document_id)
    return DocumentProgressOut(
        document_id=row.document_id,
        section_id=row.section_id,
        section_ratio=row.section_ratio,
        document_ratio=row.document_ratio,
        updated_at=row.updated_at,
    )


@router.put("/{document_id}/progress", response_model=DocumentProgressOut)
def save_document_progress(
    document_id: int,
    payload: DocumentProgressIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DocumentProgressOut:
    doc = db.get(Document, document_id)
    if doc is None:
        raise HTTPException(status_code=404, detail="文档不存在")
    section_id = payload.section_id
    if section_id is not None:
        section = db.get(Section, section_id)
        if section is None or section.document_id != doc.id:
            section_id = None
    conditions = (
        UserDocumentProgress.user_id == user.id,
        UserDocumentProgress.document_id == doc.id,
    )
    row = db.scalar(select(UserDocumentProgress).where(*conditions))
    if row is None:
        row = UserDocumentProgress(
            user_id=user.id,
            document_id=doc.id,
            section_id=section_id,
            section_ratio=payload.section_ratio,
            document_ratio=payload.document_ratio,
        )
        db.add(row)
        try:
            db.commit()
        except IntegrityError:
            # 并发保存时另一请求已创建记录，回退为更新
            db.rollback()
            row = db.scalar(select(UserDocumentProgress).where(*conditions))
            if row is None:
                raise
            row.section_id = section_id
            row.section_ratio = payload.section_ratio
            row.document_ratio = payload.document_ratio
            db.commit()
    else:
        row.section_id = section_id
        row.section_ratio = payload.section_ratio
        row.document_ratio = payload.document_ratio
        db.commit()
    db.refresh(row)
    return DocumentProgressOut(
        document_id=row.document_id,
        section_id=row.section_id,
        section_ratio=row.section_ratio,
        document_ratio=row.document_ratio,
        updated_at=row.updated_at,
    )
