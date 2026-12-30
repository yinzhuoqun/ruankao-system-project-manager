import re
from dataclasses import dataclass

import numpy as np
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.db.models import Chapter, Chunk, Document
from app.services.embedding import EmbeddingError, get_embedding_provider
from app.services.index import vector_index

RRF_K = 60


@dataclass
class RetrievedChunk:
    chunk_id: int
    section_id: int
    document_id: int
    document_title: str
    chapter_code: str | None
    chapter_title: str | None
    breadcrumb: str
    content: str
    score: float


def make_snippet(content: str, query: str = "", width: int = 220) -> str:
    content = re.sub(r"\s+", " ", content).strip()
    if len(content) <= width:
        return content
    pos = content.lower().find(query.lower()) if query else -1
    if pos < 0 and query:
        candidates = [query[i : i + 2] for i in range(len(query) - 1)]
        candidates += re.findall(r"[A-Za-z0-9_]{2,}", query)
        positions = [content.find(c) for c in candidates if c and content.find(c) >= 0]
        pos = min(positions) if positions else 0
    if pos < 0:
        pos = 0
    start = max(0, pos - 40)
    snippet = content[start : start + width]
    if start > 0:
        snippet = "…" + snippet
    if start + width < len(content):
        snippet += "…"
    return snippet


def keyword_search(
    db: Session, query: str, chapter_id: int | None = None, limit: int = 20
) -> list[tuple[int, float]]:
    query = query.strip()
    if not query:
        return []
    chapter_clause = " AND c.chapter_id = :chapter_id" if chapter_id is not None else ""
    params: dict = {"q": query, "limit": limit}
    if chapter_id is not None:
        params["chapter_id"] = chapter_id
    sql = text(
        f"""
        SELECT c.id AS chunk_id,
               MATCH(c.content) AGAINST(:q IN NATURAL LANGUAGE MODE) AS score
        FROM chunks c
        WHERE MATCH(c.content) AGAINST(:q IN NATURAL LANGUAGE MODE){chapter_clause}
        ORDER BY score DESC
        LIMIT :limit
        """
    )
    try:
        rows = db.execute(sql, params).all()
    except Exception:  # noqa: BLE001
        rows = []
    results = [(int(r.chunk_id), float(r.score)) for r in rows if r.score and r.score > 0]
    if results:
        return results

    # 兜底：短词 / 单字 / FTS 无命中时用 LIKE
    if len(query) <= 40:
        like_sql = text(
            f"""
            SELECT c.id AS chunk_id
            FROM chunks c
            WHERE (c.content LIKE :pattern OR c.breadcrumb LIKE :pattern){chapter_clause}
            ORDER BY c.id
            LIMIT :limit
            """
        )
        like_params: dict = {"pattern": f"%{query}%", "limit": limit}
        if chapter_id is not None:
            like_params["chapter_id"] = chapter_id
        try:
            rows = db.execute(like_sql, like_params).all()
        except Exception:  # noqa: BLE001
            rows = []
        results = [(int(r.chunk_id), 0.5) for r in rows]
    return results


def semantic_search(
    db: Session,
    query: str,
    chapter_id: int | None = None,
    limit: int = 20,
    min_score: float | None = None,
) -> list[tuple[int, float]]:
    provider = get_embedding_provider()
    vector = np.asarray(provider.embed_query(query), dtype=np.float32)
    results = vector_index.search(db, vector, limit, chapter_id)
    if min_score is None:
        return results
    return [(chunk_id, score) for chunk_id, score in results if score >= min_score]


def fuse_rrf(
    keyword: list[tuple[int, float]], semantic: list[tuple[int, float]]
) -> list[tuple[int, float]]:
    scores: dict[int, float] = {}
    for rank, (chunk_id, _) in enumerate(keyword, start=1):
        scores[chunk_id] = scores.get(chunk_id, 0.0) + 1.0 / (RRF_K + rank)
    for rank, (chunk_id, _) in enumerate(semantic, start=1):
        scores[chunk_id] = scores.get(chunk_id, 0.0) + 1.0 / (RRF_K + rank)
    return sorted(scores.items(), key=lambda item: -item[1])


def hydrate(db: Session, scored: list[tuple[int, float]]) -> list[RetrievedChunk]:
    if not scored:
        return []
    ids = [chunk_id for chunk_id, _ in scored]
    rows = db.execute(
        select(Chunk, Document.title, Chapter.code, Chapter.title)
        .join(Document, Document.id == Chunk.document_id)
        .outerjoin(Chapter, Chapter.id == Chunk.chapter_id)
        .where(Chunk.id.in_(ids))
    ).all()
    by_id = {chunk.id: (chunk, doc_title, ch_code, ch_title) for chunk, doc_title, ch_code, ch_title in rows}
    result: list[RetrievedChunk] = []
    for chunk_id, score in scored:
        item = by_id.get(chunk_id)
        if item is None:
            continue
        chunk, doc_title, ch_code, ch_title = item
        result.append(
            RetrievedChunk(
                chunk_id=chunk.id,
                section_id=chunk.section_id,
                document_id=chunk.document_id,
                document_title=doc_title,
                chapter_code=ch_code,
                chapter_title=ch_title,
                breadcrumb=chunk.breadcrumb,
                content=chunk.content,
                score=float(score),
            )
        )
    return result


def retrieve_for_rag(
    db: Session, question: str, chapter_id: int | None = None, top_k: int = 6
) -> list[RetrievedChunk]:
    try:
        keyword = keyword_search(db, question, chapter_id, limit=20)
    except Exception:  # noqa: BLE001
        keyword = []
    try:
        semantic = semantic_search(db, question, chapter_id, limit=20)
    except EmbeddingError:
        semantic = []
    fused = fuse_rrf(keyword, semantic)
    hydrated = hydrate(db, fused)
    picked: list[RetrievedChunk] = []
    per_section: dict[int, int] = {}
    for item in hydrated:
        count = per_section.get(item.section_id, 0)
        if count >= 2:
            continue
        per_section[item.section_id] = count + 1
        picked.append(item)
        if len(picked) >= top_k:
            break
    return picked
