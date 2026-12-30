import argparse
import hashlib
import re
import time
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.base import SessionLocal
from app.db.migrate import ensure_schema
from app.db.models import (
    Chapter,
    Chunk,
    Document,
    EmbeddingCache,
    Highlight,
    Section,
    UserDocumentProgress,
    UserNote,
)
from app.etl.chunker import ChunkData, chunk_section
from app.etl.parser import extract_highlights, parse_markdown
from app.services.embedding import (
    EmbeddingError,
    get_embedding_provider,
    vector_to_bytes,
)

PARTS: list[tuple[str, list[tuple[str, str, int]]]] = [
    (
        "第一部分 信息技术与信息系统",
        [
            ("第1章", "信息化发展", 2),
            ("第2章", "信息技术发展", 2),
            ("第3章", "信息系统治理", 2),
            ("第4章", "信息系统管理", 2),
            ("第5章", "信息系统工程", 3),
        ],
    ),
    (
        "第二部分 项目管理知识体系",
        [
            ("第6章", "项目管理概论", 3),
            ("第7章", "项目立项管理", 2),
            ("第8章", "项目整合管理", 3),
            ("第9章", "项目范围管理", 3),
            ("第10章", "项目进度管理", 3),
            ("第11章", "项目成本管理", 3),
            ("第12章", "项目质量管理", 3),
            ("第13章", "项目资源管理", 3),
            ("第14章", "项目沟通管理", 2),
            ("第15章", "项目风险管理", 3),
            ("第16章", "项目采购管理", 3),
            ("第17章", "项目干系人管理", 2),
            ("第18章", "项目绩效域", 3),
            ("第19章", "配置与变更管理", 3),
        ],
    ),
    (
        "第三部分 高级与组织级管理、法规标准",
        [
            ("第20章", "高级项目管理", 2),
            ("第21章", "项目管理科学基础", 3),
            ("第22章", "组织通用治理", 2),
            ("第23章", "组织通用管理", 2),
            ("第24章", "法律法规与标准规范", 2),
        ],
    ),
]

REFERENCE_ORDER = {
    "syllabus": 1,
    "chapter-summaries": 2,
    "exam-questions": 3,
    "mock-exam": 4,
    "answer-templates": 5,
    "essay-guide": 6,
    "essay-samples": 7,
    "calculations": 8,
    "laws-and-standards": 9,
    "mnemonics": 10,
    "glossary": 11,
}

PLAN_ORDER = {"week1": 1, "week2": 2, "week3": 3, "week4": 4, "sprint": 5}


@dataclass
class SourceFile:
    path: Path
    rel_path: str
    category: str
    day: int | None
    chapter_code: str | None
    sort_order: int


@dataclass
class IngestResult:
    status: str
    sections: int = 0
    chunks: int = 0
    highlights: int = 0
    embedded: bool = True


def seed_chapters(db: Session) -> dict[str, Chapter]:
    existing = {ch.code: ch for ch in db.scalars(select(Chapter)).all()}
    sort_order = 0
    for part_name, chapters in PARTS:
        for code, title, importance in chapters:
            sort_order += 1
            chapter = existing.get(code)
            if chapter is None:
                chapter = Chapter(
                    code=code,
                    title=title,
                    part=part_name,
                    importance=importance,
                    sort_order=sort_order,
                )
                db.add(chapter)
                existing[code] = chapter
            else:
                chapter.title = title
                chapter.part = part_name
                chapter.importance = importance
                chapter.sort_order = sort_order
    db.commit()
    return existing


def discover_sources(root: Path) -> list[SourceFile]:
    sources: list[SourceFile] = []
    if not root.exists():
        return sources

    def rel(path: Path) -> str:
        return path.relative_to(root).as_posix()

    learning_dir = root / "learning-contents"
    if learning_dir.is_dir():
        for path in sorted(learning_dir.glob("*.md")):
            m = re.match(r"day(\d+)_", path.name)
            day = int(m.group(1)) if m else None
            cm = re.search(r"第(\d+)章", path.name)
            chapter_code = f"第{int(cm.group(1))}章" if cm else None
            category = "learning" if day is not None and day <= 29 and chapter_code else "special"
            sources.append(
                SourceFile(
                    path=path,
                    rel_path=rel(path),
                    category=category,
                    day=day,
                    chapter_code=chapter_code,
                    sort_order=day or 0,
                )
            )

    references_dir = root / "references"
    if references_dir.is_dir():
        for path in sorted(references_dir.glob("*.md")):
            sources.append(
                SourceFile(
                    path=path,
                    rel_path=rel(path),
                    category="reference",
                    day=None,
                    chapter_code=None,
                    sort_order=REFERENCE_ORDER.get(path.stem, 99),
                )
            )

    comparisons_dir = root / "knowledge-comparisons"
    if comparisons_dir.is_dir():
        idx = 0
        for path in sorted(comparisons_dir.glob("*.md")):
            if path.name.lower() == "readme.md":
                continue
            sources.append(
                SourceFile(
                    path=path,
                    rel_path=rel(path),
                    category="comparison",
                    day=None,
                    chapter_code=None,
                    sort_order=idx,
                )
            )
            idx += 1

    plan_dir = root / "study-plan"
    if plan_dir.is_dir():
        for path in sorted(plan_dir.glob("*.md")):
            if path.name.lower() == "readme.md":
                continue
            sources.append(
                SourceFile(
                    path=path,
                    rel_path=rel(path),
                    category="plan",
                    day=None,
                    chapter_code=None,
                    sort_order=PLAN_ORDER.get(path.stem, 99),
                )
            )
    return sources


def clean_title(raw_title: str, fallback: str) -> str:
    title = raw_title.strip()
    title = re.sub(r"\s*★+\s*$", "", title)
    m = re.match(r"^Day\s*0*(\d+)\s*详细学习内容：\s*(.+)$", title)
    if m:
        return f"Day {int(m.group(1))}：{m.group(2).strip()}"
    m = re.match(r"^Day\s*0*(\d+)\s+(.+)$", title)
    if m:
        return f"Day {int(m.group(1))}：{m.group(2).strip()}"
    return title or fallback


def delete_document_data(db: Session, document_id: int) -> None:
    db.execute(delete(Chunk).where(Chunk.document_id == document_id))
    db.execute(delete(Highlight).where(Highlight.document_id == document_id))
    db.execute(delete(Section).where(Section.document_id == document_id))
    db.execute(delete(Document).where(Document.id == document_id))


def snapshot_user_data(
    db: Session, document_id: int
) -> tuple[
    list[tuple[int, int, str, int]],
    list[dict],
    list[tuple[int, int | None]],
]:
    """重新生成文档前，暂存该篇的用户笔记与阅读进度，避免随小节删除而丢失。"""
    old_sections = [
        (sec.id, sec.level, sec.title, sec.sort_order)
        for sec in db.scalars(
            select(Section)
            .where(Section.document_id == document_id)
            .order_by(Section.sort_order, Section.id)
        )
    ]
    saved_notes = [
        {
            "user_id": note.user_id,
            "section_id": note.section_id,
            "start_offset": note.start_offset,
            "end_offset": note.end_offset,
            "quote": note.quote,
            "note": note.note,
            "color": note.color,
            "category": note.category,
            "created_at": note.created_at,
            "updated_at": note.updated_at,
        }
        for note in db.scalars(
            select(UserNote).where(UserNote.document_id == document_id)
        )
    ]
    saved_progress = [
        (row.id, row.section_id)
        for row in db.scalars(
            select(UserDocumentProgress).where(
                UserDocumentProgress.document_id == document_id
            )
        )
    ]
    return old_sections, saved_notes, saved_progress


def map_section_ids(
    old_sections: list[tuple[int, int, str, int]],
    new_sections: list[tuple[int, int, str, int, str]],
) -> dict[int, int]:
    """旧小节 id -> 新小节 id：优先按层级+标题匹配，其次按顺序匹配。"""
    by_key: dict[tuple[int, str], list[int]] = {}
    by_order: dict[int, int] = {}
    for nid, level, title, sort_order, _content_md in new_sections:
        by_key.setdefault((level, title.strip()), []).append(nid)
        by_order[sort_order] = nid
    used: set[int] = set()
    mapping: dict[int, int] = {}
    for sid, level, title, sort_order in old_sections:
        target = next(
            (cid for cid in by_key.get((level, title.strip()), []) if cid not in used),
            None,
        )
        if target is None:
            candidate = by_order.get(sort_order)
            if candidate is not None and candidate not in used:
                target = candidate
        if target is None:
            remaining = [
                (nid, order)
                for nid, _level, _title, order, _content in new_sections
                if nid not in used
            ]
            if remaining:
                target = min(remaining, key=lambda item: abs(item[1] - sort_order))[0]
        if target is not None:
            used.add(target)
            mapping[sid] = target
    return mapping


def find_section_by_quote(
    new_sections: list[tuple[int, int, str, int, str]], quote: str
) -> int | None:
    text = (quote or "").strip()
    if len(text) < 2:
        return None
    for nid, _level, _title, _sort_order, content_md in new_sections:
        if text in content_md:
            return nid
    return None


def restore_user_data(
    db: Session,
    document_id: int,
    old_sections: list[tuple[int, int, str, int]],
    saved_notes: list[dict],
    saved_progress: list[tuple[int, int | None]],
    new_sections: list[tuple[int, int, str, int, str]],
) -> None:
    """把暂存的用户笔记与阅读进度挂回重新生成后的文档/小节。"""
    section_map = map_section_ids(old_sections, new_sections)
    for note in saved_notes:
        old_section_id = note["section_id"]
        new_section_id = None
        if old_section_id is not None:
            new_section_id = section_map.get(old_section_id)
            if new_section_id is None:
                new_section_id = find_section_by_quote(new_sections, note["quote"])
        db.add(
            UserNote(
                user_id=note["user_id"],
                document_id=document_id,
                section_id=new_section_id,
                start_offset=note["start_offset"],
                end_offset=note["end_offset"],
                quote=note["quote"],
                note=note["note"],
                color=note["color"],
                category=note["category"],
                created_at=note["created_at"],
                updated_at=note["updated_at"],
            )
        )
    for progress_id, old_section_id in saved_progress:
        new_section_id = (
            section_map.get(old_section_id) if old_section_id is not None else None
        )
        db.execute(
            update(UserDocumentProgress)
            .where(UserDocumentProgress.id == progress_id)
            .values(section_id=new_section_id)
        )


def get_or_compute_vectors(
    db: Session, provider, embed_texts: dict[str, str]
) -> dict[str, bytes]:
    """content_hash -> embed_text，优先命中缓存，缺失的批量调用向量模型。"""
    if not embed_texts:
        return {}
    model = provider.model_name
    hashes = list(embed_texts.keys())
    cached: dict[str, bytes] = {}
    for start in range(0, len(hashes), 500):
        part = hashes[start : start + 500]
        rows = db.execute(
            select(EmbeddingCache.content_hash, EmbeddingCache.vector).where(
                EmbeddingCache.model == model,
                EmbeddingCache.content_hash.in_(part),
            )
        ).all()
        for content_hash, vector in rows:
            cached[content_hash] = bytes(vector)

    missing = [h for h in hashes if h not in cached]
    if missing:
        batch_size = max(1, settings.embedding_batch_size)
        for start in range(0, len(missing), batch_size):
            part = missing[start : start + batch_size]
            vectors = provider.embed_documents([embed_texts[h] for h in part])
            for content_hash, vector in zip(part, vectors):
                blob = vector_to_bytes(vector)
                cached[content_hash] = blob
                db.add(
                    EmbeddingCache(
                        content_hash=content_hash,
                        model=model,
                        dim=len(blob) // 4,
                        vector=blob,
                    )
                )
        db.flush()
    return cached


def ingest_source(
    db: Session,
    src: SourceFile,
    chapter_map: dict[str, Chapter],
    provider,
    rebuild: bool,
) -> IngestResult:
    raw = src.path.read_text(encoding="utf-8")
    content_hash = hashlib.sha256(raw.encode("utf-8")).hexdigest()
    existing = db.scalar(select(Document).where(Document.source_path == src.rel_path))
    if existing and existing.content_hash == content_hash and not rebuild:
        return IngestResult(status="skipped")

    status = "updated" if existing else "created"
    old_sections: list[tuple[int, int, str, int]] = []
    saved_notes: list[dict] = []
    saved_progress: list[tuple[int, int | None]] = []
    if existing:
        # 保留文档 id，仅重建小节/分段/速记点；用户笔记与阅读进度先暂存再挂回
        old_sections, saved_notes, saved_progress = snapshot_user_data(db, existing.id)
        db.execute(delete(Chunk).where(Chunk.document_id == existing.id))
        db.execute(delete(Highlight).where(Highlight.document_id == existing.id))
        db.execute(delete(UserNote).where(UserNote.document_id == existing.id))
        db.execute(delete(Section).where(Section.document_id == existing.id))
        db.flush()

    parsed = parse_markdown(raw)
    title = clean_title(parsed.title, src.path.stem)
    chapter = chapter_map.get(src.chapter_code) if src.chapter_code else None
    root = f"{chapter.code} {chapter.title}" if chapter else title

    if existing:
        doc = existing
        doc.category = src.category
        doc.title = title
        doc.day = src.day
        doc.chapter_id = chapter.id if chapter else None
        doc.intro_md = parsed.intro_md or None
        doc.content_hash = content_hash
        doc.char_count = len(raw)
        doc.sort_order = src.sort_order
        db.add(doc)
    else:
        doc = Document(
            source_path=src.rel_path,
            category=src.category,
            title=title,
            day=src.day,
            chapter_id=chapter.id if chapter else None,
            intro_md=parsed.intro_md or None,
            content_hash=content_hash,
            char_count=len(raw),
            sort_order=src.sort_order,
        )
        db.add(doc)
    db.flush()

    section_ids: dict[int, int] = {}
    new_sections: list[tuple[int, int, str, int, str]] = []
    draft_rows: list[tuple[int, ChunkData]] = []
    section_count = 0
    highlight_count = 0
    highlight_sort = 0

    for idx, ps in enumerate(parsed.sections):
        parent_id = section_ids.get(ps.parent_index) if ps.parent_index is not None else None
        breadcrumb = f"{root} > " + " > ".join(ps.path_titles)
        if len(breadcrumb) > 500:
            breadcrumb = breadcrumb[:500]
        sec = Section(
            document_id=doc.id,
            parent_id=parent_id,
            level=ps.level,
            title=ps.title,
            breadcrumb=breadcrumb,
            content_md=ps.content_md,
            sort_order=idx,
        )
        db.add(sec)
        db.flush()
        section_ids[idx] = sec.id
        new_sections.append((sec.id, ps.level, ps.title, idx, ps.content_md))
        section_count += 1

        if ps.content_md.strip():
            for chunk in chunk_section(ps.content_md, breadcrumb):
                draft_rows.append((sec.id, chunk))
            for kind, text in extract_highlights(ps.content_md):
                db.add(
                    Highlight(
                        document_id=doc.id,
                        section_id=sec.id,
                        chapter_id=chapter.id if chapter else None,
                        type=kind,
                        content=text,
                        sort_order=highlight_sort,
                    )
                )
                highlight_sort += 1
                highlight_count += 1

    if existing:
        restore_user_data(
            db,
            doc.id,
            old_sections,
            saved_notes,
            saved_progress,
            new_sections,
        )

    embedded = True
    vectors: dict[str, bytes] = {}
    if draft_rows:
        embed_texts = {cd.content_hash: cd.embed_text for _, cd in draft_rows}
        try:
            vectors = get_or_compute_vectors(db, provider, embed_texts)
        except EmbeddingError as exc:
            embedded = False
            print(f"[warn] {src.rel_path} 向量计算失败：{exc}")

    model = provider.model_name
    counters: dict[int, int] = {}
    for section_id, cd in draft_rows:
        chunk_index = counters.get(section_id, 0)
        counters[section_id] = chunk_index + 1
        blob = vectors.get(cd.content_hash)
        db.add(
            Chunk(
                document_id=doc.id,
                section_id=section_id,
                chapter_id=chapter.id if chapter else None,
                chunk_index=chunk_index,
                content=cd.content,
                breadcrumb=cd.breadcrumb,
                tags=cd.tags,
                char_count=cd.char_count,
                content_hash=cd.content_hash,
                embedding=blob,
                embedding_model=model if blob else None,
                embedding_dim=(len(blob) // 4) if blob else None,
            )
        )
    db.commit()
    return IngestResult(
        status=status,
        sections=section_count,
        chunks=len(draft_rows),
        highlights=highlight_count,
        embedded=embedded,
    )


def embed_missing(db: Session, provider) -> tuple[int, int]:
    """为缺少向量的分段补算向量，返回（成功数，仍缺失数）。"""
    rows = db.execute(
        select(Chunk.id, Chunk.content, Chunk.breadcrumb, Chunk.content_hash).where(
            Chunk.embedding.is_(None)
        )
    ).all()
    if not rows:
        return 0, 0
    embed_texts = {r.content_hash: f"{r.breadcrumb}\n{r.content}" for r in rows}
    try:
        vectors = get_or_compute_vectors(db, provider, embed_texts)
    except EmbeddingError as exc:
        print(f"[warn] 补算向量失败：{exc}")
        return 0, len(rows)
    model = provider.model_name
    done = 0
    for row in rows:
        blob = vectors.get(row.content_hash)
        if blob:
            db.execute(
                update(Chunk)
                .where(Chunk.id == row.id)
                .values(
                    embedding=blob,
                    embedding_model=model,
                    embedding_dim=len(blob) // 4,
                )
            )
            done += 1
    db.commit()
    return done, len(rows) - done


def update_chapter_summaries(
    db: Session, content_root: Path, chapter_map: dict[str, Chapter]
) -> None:
    path = content_root / "references" / "chapter-summaries.md"
    if not path.exists():
        return
    parsed = parse_markdown(path.read_text(encoding="utf-8"))
    for sec in parsed.sections:
        if sec.level != 2:
            continue
        m = re.match(r"^第\s*(\d+)\s*章", sec.title)
        if not m:
            continue
        chapter = chapter_map.get(f"第{int(m.group(1))}章")
        if chapter is not None:
            chapter.summary_md = sec.content_md.strip() or None
    db.commit()


def update_chapter_day_ranges(db: Session, chapter_map: dict[str, Chapter]) -> None:
    rows = db.execute(
        select(Document.chapter_id, func.min(Document.day), func.max(Document.day))
        .where(Document.category == "learning", Document.chapter_id.isnot(None))
        .group_by(Document.chapter_id)
    ).all()
    by_id = {ch.id: ch for ch in chapter_map.values()}
    for chapter_id, day_min, day_max in rows:
        chapter = by_id.get(chapter_id)
        if chapter is not None:
            chapter.day_from = int(day_min) if day_min is not None else None
            chapter.day_to = int(day_max) if day_max is not None else None
    db.commit()


def main() -> None:
    arg_parser = argparse.ArgumentParser(description="将 Markdown 知识库解析入库 MySQL")
    arg_parser.add_argument(
        "--rebuild",
        action="store_true",
        help="全量原地重建文档/小节/分段/速记点（保留文档 id、用户笔记与阅读进度，向量缓存保留）",
    )
    arg_parser.add_argument(
        "--only",
        default="",
        help="只处理路径或文件名包含该关键字的文档，如 第8章 或 day10",
    )
    arg_parser.add_argument(
        "--embed-only",
        action="store_true",
        help="只补算缺失的向量，不重新解析文档",
    )
    args = arg_parser.parse_args()

    started = time.time()
    ensure_schema()
    db = SessionLocal()
    try:
        chapter_map = seed_chapters(db)
        provider = get_embedding_provider()

        if args.embed_only:
            done, remain = embed_missing(db, provider)
            print(f"补算向量：成功 {done}，仍缺失 {remain}")
            return

        if args.rebuild and not args.only:
            # 不清空文档表：逐篇原地重建，保留 document_id 与用户笔记、阅读进度等数据
            print("开始全量重建文档内容（向量缓存保留，用户数据将按小节重新挂载）")

        sources = discover_sources(settings.content_root)
        if args.only:
            sources = [
                s for s in sources if args.only in s.rel_path or args.only in s.path.name
            ]
        if not sources:
            print(f"未找到待处理文档，请检查 CONTENT_ROOT：{settings.content_root}")
            return

        totals = {
            "created": 0,
            "updated": 0,
            "skipped": 0,
            "sections": 0,
            "chunks": 0,
            "highlights": 0,
        }
        for src in sources:
            res = ingest_source(db, src, chapter_map, provider, args.rebuild)
            totals[res.status] = totals.get(res.status, 0) + 1
            totals["sections"] += res.sections
            totals["chunks"] += res.chunks
            totals["highlights"] += res.highlights
            flag = "" if res.embedded else "（向量待补算）"
            print(
                f"[{res.status}] {src.rel_path} 小节 {res.sections} "
                f"分段 {res.chunks} 速记点 {res.highlights}{flag}"
            )

        if args.rebuild and not args.only:
            # 清理源文件已被删除的文档（相应用户数据一并移除）
            source_paths = [s.rel_path for s in sources]
            stale_docs = db.scalars(
                select(Document).where(Document.source_path.notin_(source_paths))
            ).all()
            for stale in stale_docs:
                delete_document_data(db, stale.id)
            if stale_docs:
                db.commit()
                print(f"已清理 {len(stale_docs)} 篇已删除源文件对应的文档")

        update_chapter_summaries(db, settings.content_root, chapter_map)
        update_chapter_day_ranges(db, chapter_map)

        # 内容重建后同步模考题库中的教材题目（表不存在时跳过）
        try:
            from app.services.quiz_bank import sync_digest_questions

            quiz_result = sync_digest_questions(db)
            print(
                f"模考题库同步：新增 {quiz_result['created']}，"
                f"更新 {quiz_result['updated']}，移除 {quiz_result['removed']}"
            )
        except Exception as exc:  # noqa: BLE001
            print(f"模考题库同步跳过：{exc}")

        done, remain = embed_missing(db, provider)
        if done or remain:
            print(f"补算向量：成功 {done}，仍缺失 {remain}")

        print(
            f"完成：新增 {totals['created']}，更新 {totals['updated']}，跳过 {totals['skipped']}；"
            f"小节 {totals['sections']}，分段 {totals['chunks']}，速记点 {totals['highlights']}；"
            f"耗时 {time.time() - started:.1f}s"
        )
    finally:
        db.close()


if __name__ == "__main__":
    main()
