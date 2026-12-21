import re
from dataclasses import dataclass, field

HEADING_RE = re.compile(r"^(#{1,4})\s+(.*\S)\s*$")
FENCE_RE = re.compile(r"^\s*(```|~~~)")
HIGHLIGHT_RE = re.compile(
    r"【(口诀|考点|易错|辨析|公式)】\s*([^\n]+(?:\n(?![ \t]*\n|【)[^\n]+)*)"
)
HIGHLIGHT_TYPES = ("口诀", "考点", "易错", "辨析", "公式")


@dataclass
class ParsedSection:
    level: int
    title: str
    content_md: str = ""
    parent_index: int | None = None
    path_titles: list[str] = field(default_factory=list)


@dataclass
class ParsedDocument:
    title: str
    intro_md: str
    sections: list[ParsedSection]
    raw_text: str


def parse_markdown(text: str) -> ParsedDocument:
    text = text.replace("\r\n", "\n").replace("\r", "\n").lstrip("\ufeff")
    lines = text.split("\n")
    title = ""
    intro_lines: list[str] = []
    sections: list[ParsedSection] = []
    current: ParsedSection | None = None
    buf: list[str] = []
    in_fence = False
    fence_marker = ""

    def flush() -> None:
        nonlocal buf
        content = "\n".join(buf).strip("\n")
        buf = []
        if current is None:
            if content.strip():
                intro_lines.append(content)
        else:
            current.content_md = content

    for line in lines:
        stripped = line.strip()
        if FENCE_RE.match(line):
            marker = stripped[:3]
            if not in_fence:
                in_fence = True
                fence_marker = marker
            elif stripped.startswith(fence_marker):
                in_fence = False
            buf.append(line)
            continue
        if not in_fence:
            m = HEADING_RE.match(line)
            if m:
                hashes, heading = m.group(1), m.group(2).strip()
                if len(hashes) == 1 and not title:
                    flush()
                    title = heading
                    continue
                flush()
                current = ParsedSection(level=len(hashes), title=heading)
                sections.append(current)
                continue
        buf.append(line)
    flush()

    stack: list[tuple[int, int]] = []
    for idx, sec in enumerate(sections):
        while stack and stack[-1][0] >= sec.level:
            stack.pop()
        if stack:
            sec.parent_index = stack[-1][1]
            sec.path_titles = sections[stack[-1][1]].path_titles + [sec.title]
        else:
            sec.path_titles = [sec.title]
        stack.append((sec.level, idx))

    return ParsedDocument(
        title=title,
        intro_md="\n\n".join(intro_lines).strip(),
        sections=sections,
        raw_text=text,
    )


def extract_highlights(content_md: str) -> list[tuple[str, str]]:
    items: list[tuple[str, str]] = []
    seen: set[str] = set()
    for m in HIGHLIGHT_RE.finditer(content_md):
        kind = m.group(1)
        body = m.group(2).strip()
        if not body:
            continue
        text = f"【{kind}】{body}"
        if len(text) > 600:
            text = text[:600] + "…"
        if text in seen:
            continue
        seen.add(text)
        items.append((kind, text))
    return items
