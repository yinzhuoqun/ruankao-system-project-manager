from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.core.config import settings
from app.db.models import Chapter, Chunk, Document, Highlight, Section, User
from app.schemas.knowledge import MetaResponse

router = APIRouter(tags=["meta"])


@router.get("/meta", response_model=MetaResponse)
def get_meta(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MetaResponse:
    return MetaResponse(
        chapter_count=int(db.scalar(select(func.count(Chapter.id))) or 0),
        document_count=int(db.scalar(select(func.count(Document.id))) or 0),
        section_count=int(db.scalar(select(func.count(Section.id))) or 0),
        chunk_count=int(db.scalar(select(func.count(Chunk.id))) or 0),
        highlight_count=int(db.scalar(select(func.count(Highlight.id))) or 0),
        embedded_chunk_count=int(
            db.scalar(select(func.count(Chunk.id)).where(Chunk.embedding.is_not(None))) or 0
        ),
        embedding_model=settings.embedding_model,
        llm_ready=settings.llm_ready,
        llm_model=settings.llm_model,
    )
