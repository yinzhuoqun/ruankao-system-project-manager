"""案例题解析：从学习内容的案例分析小节提取背景、问题与参考答案要点。"""

import hashlib
import re
from dataclasses import dataclass, field

BACKGROUND_RE = re.compile(r"\*\*\s*背景\s*[：:]?\s*\*\*\s*[：:]?")
ANSWER_HEAD_RE = re.compile(r"\*\*\s*(?:参考答案要点|参考答案|答案要点)\s*[：:]?\s*\*\*\s*[：:]?")
QUESTION_BLOCK_RE = re.compile(
    r"\*\*\s*问题\s*([一二三四五六七八九十]{1,3}|\d{1,2})\s*[：:]?\s*\*\*"
)
NUMBERED_RE = re.compile(r"^\s*(\d{1,2})\s*[\.、．]\s*(.+)\s*$")
PAREN_RE = re.compile(r"^\s*[（(]\s*(\d{1,2})\s*[）)]\s*(.+)\s*$")
BULLET_RE = re.compile(r"^\s*[-*•·]\s+(.+)\s*$")
MARKER_RE = re.compile(r"^\s*【[^】]{1,8}】\s*(.+)\s*$")

CN_DIGITS = {
    "一": 1,
    "二": 2,
    "三": 3,
    "四": 4,
    "五": 5,
    "六": 6,
    "七": 7,
    "八": 8,
    "九": 9,
    "十": 10,
}


@dataclass
class ParsedCaseQuestion:
    number: int
    text: str


@dataclass
class ParsedCasePoint:
    question_number: int
    text: str


@dataclass
class ParsedCase:
    background: str = ""
    questions: list[ParsedCaseQuestion] = field(default_factory=list)
    points: list[ParsedCasePoint] = field(default_factory=list)


def case_uid(document_id: int, section_id: int) -> str:
    raw = f"{document_id}:{section_id}".encode("utf-8")
    return hashlib.sha1(raw).hexdigest()[:20]


def _clean(text: str) -> str:
    text = text.replace("**", "")
    return re.sub(r"\s+", " ", text).strip()


def _number(raw: str) -> int:
    if raw.isdigit():
        return int(raw)
    if raw in CN_DIGITS:
        return CN_DIGITS[raw]
    if raw.startswith("十"):
        return 10 + CN_DIGITS.get(raw[1:], 0) if len(raw) > 1 else 10
    return 1


def _extract_background(md: str, limit: int) -> str:
    match = BACKGROUND_RE.search(md, 0, limit)
    if not match:
        return ""
    question = QUESTION_BLOCK_RE.search(md, match.end(), limit)
    end = question.start() if question else limit
    return md[match.end() : end].strip()


def _parse_questions(md: str) -> list[ParsedCaseQuestion]:
    blocks = list(QUESTION_BLOCK_RE.finditer(md))
    first_answer = ANSWER_HEAD_RE.search(md)
    first_answer_pos = first_answer.start() if first_answer else len(md)
    answer_heads = [match.start() for match in ANSWER_HEAD_RE.finditer(md)]
    questions: list[ParsedCaseQuestion] = []
    seen: set[int] = set()
    for index, match in enumerate(blocks):
        number = _number(match.group(1))
        heading = md[match.start() : match.end()]
        next_char = md[match.end() : match.end() + 1]
        has_colon = "：" in heading or ":" in heading or next_char in ("：", ":")
        # 参考答案区里不带冒号的「**问题 N**」是答案分组标题，不是题目
        if match.start() > first_answer_pos and not has_colon:
            continue
        if number in seen:
            continue
        ends: list[int] = []
        if index + 1 < len(blocks):
            ends.append(blocks[index + 1].start())
        next_answer = next((pos for pos in answer_heads if pos > match.end()), None)
        if next_answer is not None:
            ends.append(next_answer)
        end = min(ends) if ends else len(md)
        text = _clean(md[match.end() : end]).lstrip("：:，,、 ")
        if not text:
            continue
        seen.add(number)
        questions.append(ParsedCaseQuestion(number, text))
    if questions:
        return questions
    # 形式二：单一「问题」小节 + 编号列表
    question_zone = md[:first_answer_pos]
    current: ParsedCaseQuestion | None = None
    for raw_line in question_zone.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        match = NUMBERED_RE.match(line) or PAREN_RE.match(line)
        if match:
            current = ParsedCaseQuestion(_number(match.group(1)), _clean(match.group(2)))
            questions.append(current)
        elif current is not None:
            current.text = _clean(f"{current.text} {line}")
    return questions


def _extract_points(answer_zone: str) -> list[ParsedCasePoint]:
    points: list[ParsedCasePoint] = []
    group = 1
    group_text: dict[int, list[str]] = {}
    groups_with_points: set[int] = set()
    current: ParsedCasePoint | None = None

    def add_point(text: str) -> None:
        nonlocal current
        text = _clean(text)
        if not text:
            return
        current = ParsedCasePoint(group, text)
        points.append(current)
        groups_with_points.add(group)

    for raw_line in answer_zone.splitlines():
        line = raw_line.strip()
        if not line:
            current = None
            continue
        head = QUESTION_BLOCK_RE.match(line)
        if head:
            group = _number(head.group(1))
            current = None
            continue
        numbered = NUMBERED_RE.match(line) or PAREN_RE.match(line)
        if numbered and not BULLET_RE.match(line):
            group = _number(numbered.group(1))
            current = None
            group_text.setdefault(group, []).append(numbered.group(2))
            continue
        marker = MARKER_RE.match(line)
        if marker:
            add_point(marker.group(1))
            continue
        bullet = BULLET_RE.match(line)
        if bullet:
            add_point(bullet.group(1))
            continue
        group_text.setdefault(group, []).append(line)
        if current is not None:
            current.text = _clean(f"{current.text} {line}")

    # 没有项目符号/标记的小组：整段文字作为一条要点
    for group_number, lines in group_text.items():
        if group_number in groups_with_points:
            continue
        text = _clean(" ".join(lines))
        if text:
            points.append(ParsedCasePoint(group_number, text))
    points.sort(key=lambda item: item.question_number)
    return points


def parse_case(content_md: str) -> ParsedCase | None:
    """解析案例分析小节；没有参考答案要点时返回 None。"""
    answer_head = ANSWER_HEAD_RE.search(content_md)
    if answer_head is None:
        return None
    background = _extract_background(content_md, answer_head.start())
    questions = _parse_questions(content_md)
    points = _extract_points(content_md[answer_head.end() :])
    if not points:
        return None
    return ParsedCase(background=background, questions=questions, points=points)
