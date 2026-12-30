"""练习题目解析：从学习内容的「综合知识」小节 Markdown 中提取单选题。"""

import hashlib
import re
from dataclasses import dataclass, field

QUESTION_START_RE = re.compile(r"^\s*\*{0,2}\s*(\d{1,2})\s*[\.、．]\s*(.+?)\s*\*{0,2}\s*$")
OPTION_RE = re.compile(r"^\s*\*{0,2}\s*([A-Da-d])\s*[\.．、]\s*(.+?)\s*\*{0,2}\s*$")
ANSWER_RE = re.compile(r"【答案】\s*([A-Da-d](?:\s*[,，、/]\s*[A-Da-d])*)")
ANALYSIS_RE = re.compile(r"^\s*【解析】\s*(.*)$")


@dataclass
class ParsedQuestion:
    number: int
    stem: str
    options: dict[str, str] = field(default_factory=dict)
    answer: str = ""
    analysis: str = ""


def question_uid(document_id: int, number: int, stem: str) -> str:
    """题目标识：文档 + 题号 + 题干哈希，文档内容更新后旧记录自动失效。"""
    raw = f"{document_id}:{number}:{stem.strip()}".encode("utf-8")
    return hashlib.sha1(raw).hexdigest()[:20]


def parse_questions(content_md: str) -> list[ParsedQuestion]:
    """解析小节内的单选题。

    支持两种题号写法（`**1. 题干**` 与纯 `1. 题干`），答案与解析支持
    `【答案】B` + 下一行 `【解析】...`，以及 `【答案】B。解析内容` 的行内写法。
    """
    items: list[ParsedQuestion] = []
    cur: ParsedQuestion | None = None
    for raw in content_md.splitlines():
        line = raw.strip()
        if not line:
            continue
        m = QUESTION_START_RE.match(line)
        if m and not line.startswith("【"):
            num = int(m.group(1))
            expected = (cur.number + 1) if cur else 1
            if num == expected:
                cur = ParsedQuestion(number=num, stem=m.group(2).strip())
                items.append(cur)
                continue
        if cur is None:
            continue
        am = ANSWER_RE.search(line)
        if am:
            cur.answer = "".join(ch.upper() for ch in am.group(1) if ch.isalpha())
            tail = line[am.end() :].strip()
            if "【解析】" in tail:
                tail = tail.split("【解析】", 1)[1].strip()
            tail = tail.lstrip("。.．:：,， ").strip()
            if tail and not cur.analysis:
                cur.analysis = tail
            continue
        em = ANALYSIS_RE.match(line)
        if em:
            cur.analysis = em.group(1).strip()
            continue
        om = OPTION_RE.match(line)
        if om and om.group(1).upper() not in cur.options:
            cur.options[om.group(1).upper()] = om.group(2).strip()
            continue
        if cur.analysis:
            cur.analysis += "\n" + line
        elif not cur.options:
            cur.stem += line
    return [
        q
        for q in items
        if len(q.options) >= 2
        and q.answer
        and all(ch in q.options for ch in q.answer)
        and q.stem
    ]
