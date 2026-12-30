from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.core.config import settings
from app.db.models import Chapter, User
from app.schemas.knowledge import SearchResponse, SearchResult
from app.services.embedding import EmbeddingError
from app.services.retrieval import (
    fuse_rrf,
    hydrate,
    keyword_search,
    make_snippet,
    semantic_search,
)

router = APIRouter(tags=["search"])


@router.get("/search", response_model=SearchResponse)
def search(
    q: str = Query(min_length=1, max_length=200),
    mode: str = Query(default="hybrid", pattern="^(hybrid|keyword|semantic)$"),
    chapter: str | None = Query(default=None),
    limit: int = Query(default=10, ge=1, le=30),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SearchResponse:
    query = q.strip()
    if not query:
        return SearchResponse(query=q, mode=mode, total=0, results=[])

    chapter_id: int | None = None
    if chapter:
        chapter_row = db.scalar(select(Chapter).where(Chapter.code == chapter))
        if chapter_row is None:
            raise HTTPException(status_code=404, detail="章节不存在")
        chapter_id = chapter_row.id

    keyword: list[tuple[int, float]] = []
    semantic: list[tuple[int, float]] = []
    if mode in ("keyword", "hybrid"):
        keyword = keyword_search(db, query, chapter_id, limit=limit * 3)
    if mode in ("semantic", "hybrid"):
        try:
            semantic = semantic_search(
                db,
                query,
                chapter_id,
                limit=limit * 3,
                min_score=settings.semantic_min_score,
            )
        except EmbeddingError as exc:
            if mode == "semantic":
                raise HTTPException(status_code=503, detail=str(exc)) from exc
            semantic = []

    if mode == "keyword":
        scored = keyword
    elif mode == "semantic":
        scored = semantic
    else:
        if keyword and semantic:
            scored = fuse_rrf(keyword, semantic)
        else:
            scored = keyword or semantic

    hydrated = hydrate(db, scored)
    deduped: list[SearchResult] = []
    seen_sections: set[int] = set()
    for item in hydrated:
        if item.section_id in seen_sections:
            continue
        seen_sections.add(item.section_id)
        deduped.append(
            SearchResult(
                chunk_id=item.chunk_id,
                section_id=item.section_id,
                document_id=item.document_id,
                document_title=item.document_title,
                chapter_code=item.chapter_code,
                chapter_title=item.chapter_title,
                breadcrumb=item.breadcrumb,
                snippet=make_snippet(item.content, query),
                score=round(item.score, 6),
            )
        )
    # total 是实际展示条数；truncated 表示候选小节超过本次展示上限
    results = deduped[:limit]
    return SearchResponse(
        query=query,
        mode=mode,
        total=len(results),
        truncated=len(deduped) > limit,
        results=results,
    )
