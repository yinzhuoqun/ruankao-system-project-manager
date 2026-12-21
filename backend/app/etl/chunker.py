import hashlib
import re
from dataclasses import dataclass

TARGET_CHARS = 500
MAX_CHARS = 900
TABLE_MAX_CHARS = 1000
OVERLAP_CHARS = 60

CALLOUT_PATTERN = re.compile(r"【(口诀|考点|易错|辨析|公式)】")
SEPARATOR_LINES = {"---", "***", "___"}


@dataclass
class ChunkData:
    content: str
    embed_text: str
    breadcrumb: str
    tags: list[str]
    char_count: int
    content_hash: str


def _is_fence(block: str) -> bool:
    head = block.lstrip()
    return head.startswith("```") or head.startswith("~~~")


def _is_mermaid(block: str) -> bool:
    return block.lstrip().startswith("```mermaid")


def _is_table(block: str) -> bool:
    return block.lstrip().startswith("|")


def split_blocks(md: str) -> list[str]:
    """按空行切块，围栏代码块与表格各自保持完整。"""
    lines = md.split("\n")
    blocks: list[str] = []
    buf: list[str] = []
    in_fence = False
    fence_marker = ""

    def flush_buf() -> None:
        if buf:
            text = "\n".join(buf).strip("\n")
            if text.strip():
                blocks.append(text)
            buf.clear()

    i = 0
    while i < len(lines):
        line = lines[i]
        stripped = line.strip()
        if in_fence:
            buf.append(line)
            if stripped.startswith(fence_marker):
                in_fence = False
                flush_buf()
            i += 1
            continue
        if stripped.startswith("```") or stripped.startswith("~~~"):
            flush_buf()
            in_fence = True
            fence_marker = stripped[:3]
            buf.append(line)
            i += 1
            continue
        if not stripped:
            flush_buf()
            i += 1
            continue
        if stripped.startswith("|"):
            flush_buf()
            table_lines = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                table_lines.append(lines[i])
                i += 1
            blocks.append("\n".join(table_lines))
            continue
        buf.append(line)
        i += 1
    flush_buf()
    return blocks


def _split_table(block: str, max_chars: int = TABLE_MAX_CHARS) -> list[str]:
    if len(block) <= max_chars:
        return [block]
    lines = block.split("\n")
    if len(lines) < 3:
        return [block]
    header = lines[:2]
    rows = lines[2:]
    header_len = len("\n".join(header))
    parts: list[str] = []
    cur = header[:]
    cur_len = header_len
    for row in rows:
        if cur_len + len(row) + 1 > max_chars and len(cur) > len(header):
            parts.append("\n".join(cur))
            cur = header[:]
            cur_len = header_len
        cur.append(row)
        cur_len += len(row) + 1
    if len(cur) > len(header):
        parts.append("\n".join(cur))
    return parts or [block]


def _split_text(block: str, max_chars: int = 600, overlap: int = OVERLAP_CHARS) -> list[str]:
    if len(block) <= max_chars:
        return [block]
    sentences = re.split(r"(?<=[。！？；!?;\n])", block)
    parts: list[str] = []
    cur = ""
    for sent in sentences:
        if not sent:
            continue
        if len(cur) + len(sent) <= max_chars:
            cur += sent
            continue
        if cur.strip():
            parts.append(cur.strip())
            tail = cur[-overlap:]
            cur = tail + sent if len(tail) + len(sent) <= max_chars else sent
        else:
            cur = sent
        while len(cur) > max_chars:
            parts.append(cur[:max_chars].strip())
            cur = cur[max_chars - overlap :]
    if cur.strip():
        parts.append(cur.strip())
    return parts or [block]


def chunk_section(
    content_md: str,
    breadcrumb: str,
    target: int = TARGET_CHARS,
    max_chars: int = MAX_CHARS,
) -> list[ChunkData]:
    blocks: list[tuple[str, str]] = []
    for raw in split_blocks(content_md):
        if _is_mermaid(raw):
            # mermaid 仅用于展示，不进入检索
            continue
        if _is_fence(raw):
            if len(raw) > max_chars * 2:
                for part in _split_text(raw, max_chars=max_chars):
                    blocks.append(("text", part))
            else:
                blocks.append(("code", raw))
            continue
        if _is_table(raw):
            for part in _split_table(raw):
                blocks.append(("table", part))
            continue
        for part in _split_text(raw, max_chars=max_chars - 100):
            blocks.append(("text", part))

    blocks = [
        (kind, text)
        for kind, text in blocks
        if text.strip() and text.strip() not in SEPARATOR_LINES
    ]
    if not blocks:
        return []

    packed: list[str] = []
    cur: list[str] = []
    cur_len = 0
    for _, text in blocks:
        tlen = len(text)
        if cur and cur_len + tlen + 2 > target:
            packed.append("\n\n".join(cur))
            cur, cur_len = [], 0
        cur.append(text)
        cur_len += tlen + 2
        if cur_len >= max_chars:
            packed.append("\n\n".join(cur))
            cur, cur_len = [], 0
    if cur:
        packed.append("\n\n".join(cur))

    chunks: list[ChunkData] = []
    for text in packed:
        content = text.strip()
        if not content:
            continue
        tags = sorted(set(CALLOUT_PATTERN.findall(content)))
        embed_text = f"{breadcrumb}\n{content}".strip()
        chunks.append(
            ChunkData(
                content=content,
                embed_text=embed_text,
                breadcrumb=breadcrumb,
                tags=tags,
                char_count=len(content),
                content_hash=hashlib.sha256(embed_text.encode("utf-8")).hexdigest(),
            )
        )
    return chunks
