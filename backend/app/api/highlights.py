from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.db.models import Chapter, Document, Highlight, Section, User
from app.schemas.knowledge import HighlightOut, HighlightsResponse

router = APIRouter(tags=["highlights"])


@router.get("/highlights", response_model=HighlightsResponse)
def list_highlights(
    type: str | None = Query(default=None),
    chapter: str | None = Query(default=None),
    limit: int = Query(default=200, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> HighlightsResponse:
    stmt = (
        select(
            Highlight,
            Document.title,
            Section.breadcrumb,
            Chapter.sort_order,
            Document.sort_order,
        )
        .join(Document, Document.id == Highlight.document_id)
        .join(Section, Section.id == Highlight.section_id)
        .outerjoin(Chapter, Chapter.id == Highlight.chapter_id)
    )
    count_stmt = select(func.count(Highlight.id)).join(
        Document, Document.id == Highlight.document_id
    )
    if type:
        stmt = stmt.where(Highlight.type == type)
        count_stmt = count_stmt.where(Highlight.type == type)
    if chapter:
        chapter_row = db.scalar(select(Chapter).where(Chapter.code == chapter))
        if chapter_row is None:
            return HighlightsResponse(total=0, items=[])
        stmt = stmt.where(Highlight.chapter_id == chapter_row.id)
        count_stmt = count_stmt.where(Highlight.chapter_id == chapter_row.id)

    total = int(db.scalar(count_stmt) or 0)
    rows = db.execute(
        stmt.order_by(
            func.coalesce(Chapter.sort_order, 999),
            Document.sort_order,
            Highlight.sort_order,
            Highlight.id,
        )
        .offset(offset)
        .limit(limit)
    ).all()
    items = [
        HighlightOut(
            id=item.id,
            type=item.type,
            content=item.content,
            section_id=item.section_id,
            document_id=item.document_id,
            chapter_id=item.chapter_id,
            breadcrumb=section_breadcrumb,
            document_title=doc_title,
        )
        for item, doc_title, section_breadcrumb, _, _ in rows
    ]
    return HighlightsResponse(total=total, items=items)
