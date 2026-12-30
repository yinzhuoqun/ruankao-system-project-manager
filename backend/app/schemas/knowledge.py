from datetime import datetime

from pydantic import BaseModel, Field


class ChapterCard(BaseModel):
    id: int
    code: str
    title: str
    importance: int
    day_from: int | None = None
    day_to: int | None = None
    document_count: int = 0
    section_count: int = 0
    # 章节首篇学习内容文档，知识地图可直接一步进入内容页
    document_id: int | None = None
    document_title: str | None = None


class PartGroup(BaseModel):
    name: str
    chapters: list[ChapterCard]


class ChaptersResponse(BaseModel):
    parts: list[PartGroup]


class DocumentSummary(BaseModel):
    id: int
    title: str
    category: str
    day: int | None = None
    chapter_id: int | None = None
    chapter_code: str | None = None
    chapter_title: str | None = None
    section_count: int = 0
    char_count: int = 0


class ChapterDetail(BaseModel):
    chapter: ChapterCard
    part: str
    summary_md: str | None = None
    documents: list[DocumentSummary]


class SectionOut(BaseModel):
    id: int
    parent_id: int | None = None
    level: int
    title: str
    content_md: str


class HighlightOut(BaseModel):
    id: int
    type: str
    content: str
    section_id: int
    document_id: int
    chapter_id: int | None = None
    breadcrumb: str | None = None
    document_title: str | None = None


class DocumentProgressIn(BaseModel):
    section_id: int | None = None
    section_ratio: float = Field(default=0.0, ge=0.0, le=1.0)
    document_ratio: float = Field(default=0.0, ge=0.0, le=1.0)


class DocumentProgressOut(BaseModel):
    document_id: int
    section_id: int | None = None
    section_ratio: float = 0.0
    document_ratio: float = 0.0
    # 为空表示该用户还没有保存过这篇文档的阅读进度
    updated_at: datetime | None = None


class DocumentDetail(BaseModel):
    document: DocumentSummary
    intro_md: str | None = None
    sections: list[SectionOut]
    highlights: list[HighlightOut]
    prev_document: DocumentSummary | None = None
    next_document: DocumentSummary | None = None


class SearchResult(BaseModel):
    chunk_id: int
    section_id: int
    document_id: int
    document_title: str
    chapter_code: str | None = None
    chapter_title: str | None = None
    breadcrumb: str
    snippet: str
    score: float


class SearchResponse(BaseModel):
    query: str
    mode: str
    total: int
    results: list[SearchResult]


class HighlightsResponse(BaseModel):
    total: int
    items: list[HighlightOut]


class MetaResponse(BaseModel):
    chapter_count: int
    document_count: int
    section_count: int
    chunk_count: int
    highlight_count: int
    embedded_chunk_count: int
    embedding_model: str
    llm_ready: bool
    llm_model: str
