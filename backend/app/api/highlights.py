from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import and_, delete, func, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_current_user_optional, get_db
from app.db.models import (
    Chapter,
    Document,
    Highlight,
    Section,
    User,
    UserHighlightMark,
    utcnow,
)
from app.schemas.knowledge import (
    HighlightMarkIn,
    HighlightMarkOut,
    HighlightOut,
    HighlightsResponse,
)

router = APIRouter(tags=["highlights"])


@router.get("/highlights", response_model=HighlightsResponse)
def list_highlights(
    type: str | None = Query(default=None),
    chapter: str | None = Query(default=None),
    mark_status: str | None = Query(default=None, pattern="^(known|unclear)$"),
    limit: int = Query(default=200, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    user: User | None = Depends(get_current_user_optional),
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
    if type:
        stmt = stmt.where(Highlight.type == type)
    if chapter:
        chapter_row = db.scalar(select(Chapter).where(Chapter.code == chapter))
        if chapter_row is None:
            return HighlightsResponse(total=0, items=[])
        stmt = stmt.where(Highlight.chapter_id == chapter_row.id)
    if mark_status:
        # 按当前账号的掌握状态过滤（背诵模式「只看不熟」）；游客没有掌握记录
        if user is None:
            return HighlightsResponse(total=0, items=[])
        stmt = stmt.join(
            UserHighlightMark,
            and_(
                UserHighlightMark.highlight_id == Highlight.id,
                UserHighlightMark.user_id == user.id,
            ),
        ).where(UserHighlightMark.status == mark_status)

    total = int(db.scalar(select(func.count()).select_from(stmt.subquery())) or 0)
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


@router.get("/highlights/marks", response_model=list[HighlightMarkOut])
def list_highlight_marks(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[HighlightMarkOut]:
    """当前账号的速记点掌握状态：已掌握 / 不熟。"""
    rows = db.scalars(
        select(UserHighlightMark)
        .where(UserHighlightMark.user_id == user.id)
        .order_by(UserHighlightMark.updated_at.desc(), UserHighlightMark.id.desc())
    ).all()
    return [
        HighlightMarkOut(highlight_id=row.highlight_id, status=row.status) for row in rows
    ]


@router.put("/highlights/{highlight_id}/mark", response_model=HighlightMarkOut)
def set_highlight_mark(
    highlight_id: int,
    payload: HighlightMarkIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> HighlightMarkOut:
    if db.get(Highlight, highlight_id) is None:
        raise HTTPException(status_code=404, detail="速记点不存在")
    row = db.scalar(
        select(UserHighlightMark).where(
            UserHighlightMark.user_id == user.id,
            UserHighlightMark.highlight_id == highlight_id,
        )
    )
    if row is None:
        row = UserHighlightMark(
            user_id=user.id,
            highlight_id=highlight_id,
            status=payload.status,
        )
        db.add(row)
    else:
        row.status = payload.status
        row.updated_at = utcnow()
    db.commit()
    return HighlightMarkOut(highlight_id=highlight_id, status=payload.status)


@router.delete("/highlights/{highlight_id}/mark")
def clear_highlight_mark(
    highlight_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    db.execute(
        delete(UserHighlightMark).where(
            UserHighlightMark.user_id == user.id,
            UserHighlightMark.highlight_id == highlight_id,
        )
    )
    db.commit()
    return {"ok": True}
