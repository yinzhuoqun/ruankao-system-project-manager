import json

from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.models import Message
from app.services.retrieval import RetrievedChunk, make_snippet

SYSTEM_PROMPT = """你是「软考高项」知识库辅导助手，服务对象是备考高级信息系统项目管理师（第 4 版）的考生。
请严格遵守以下规则：
1. 只能依据用户消息中提供的【参考资料】作答；资料没有覆盖的内容，明确说明“知识库中未找到相关内容”，不要臆造。
2. 引用资料时，在对应句子末尾标注编号，例如 [1]、[2]，编号必须与参考资料一致。
3. 不要编造教材原文、法条条号、标准编号或统计数据。
4. 回答使用简体中文，条理清晰；适合时使用列表、加粗或表格；涉及口诀、考点、易错点时请明确指出。"""


def sse_event(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


def build_context(chunks: list[RetrievedChunk], max_chars: int) -> str:
    parts: list[str] = []
    for index, chunk in enumerate(chunks, start=1):
        content = chunk.content.strip()
        if len(content) > max_chars:
            content = content[:max_chars] + "…"
        parts.append(f"[{index}] 来源：{chunk.breadcrumb}\n{content}")
    return "\n\n".join(parts)


def build_messages(
    question: str,
    chunks: list[RetrievedChunk],
    history: list[Message],
) -> list[dict]:
    messages: list[dict] = [{"role": "system", "content": SYSTEM_PROMPT}]
    for msg in history:
        if msg.role in ("user", "assistant"):
            messages.append({"role": msg.role, "content": msg.content})
    if chunks:
        context = build_context(chunks, settings.rag_max_context_chars)
        user_content = f"【参考资料】\n{context}\n\n【问题】\n{question}"
    else:
        user_content = f"【参考资料】\n（未检索到相关资料）\n\n【问题】\n{question}"
    messages.append({"role": "user", "content": user_content})
    return messages


def build_citations(chunks: list[RetrievedChunk]) -> list[dict]:
    citations: list[dict] = []
    for index, chunk in enumerate(chunks, start=1):
        citations.append(
            {
                "index": index,
                "chunk_id": chunk.chunk_id,
                "section_id": chunk.section_id,
                "document_id": chunk.document_id,
                "document_title": chunk.document_title,
                "chapter_code": chunk.chapter_code,
                "chapter_title": chunk.chapter_title,
                "breadcrumb": chunk.breadcrumb,
                "snippet": make_snippet(chunk.content, "", width=120),
            }
        )
    return citations
