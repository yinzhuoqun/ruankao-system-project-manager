import asyncio
import logging
import re
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.api.deps import ensure_ai_enabled, get_current_user, get_db
from app.core.config import settings
from app.db.base import SessionLocal
from app.db.models import Chapter, Conversation, Message, User, utcnow
from app.schemas.qa import (
    ConversationDetail,
    ConversationOut,
    MessageOut,
    QaRequest,
    QaSuggestionsOut,
)
from app.services.ai_usage import record_ai_usage
from app.services.llm import LLMError, complete_chat, stream_chat
from app.services.rag import build_citations, build_messages, sse_event
from app.services.retrieval import retrieve_for_rag

logger = logging.getLogger(__name__)
router = APIRouter(tags=["qa"])

# 每小时推荐问题缓存：仅在用户请求时生成，同一小时内的后续请求直接复用
_suggestion_lock = asyncio.Lock()
_suggestion_cache_hour = ""
_suggestion_cache_items: list[str] = []
_suggestion_cache_source = "fallback"

FALLBACK_QA_SUGGESTIONS = [
    "项目章程包含哪些主要内容？",
    "挣值分析中 CV、SV、CPI、SPI 怎么计算？",
    "配置库分为哪三个层次？",
    "风险应对策略有哪些？",
    "WBS 分解的原则和步骤是什么？",
    "关键路径法和总浮动时间怎么算？",
    "质量管理中 QA 和 QC 有什么区别？",
    "合同类型按风险分担如何选择？",
    "变更管理的基本流程是什么？",
    "干系人权力/利益方格怎么用？",
    "项目整合管理包含哪些过程？",
    "论文摘要和正文结构怎么安排？",
]


def _hour_bucket() -> tuple[str, int]:
    tz = timezone(timedelta(hours=settings.register_tz_offset_hours))
    now = datetime.now(tz)
    return now.strftime("%Y-%m-%dT%H"), int(now.timestamp() // 3600)


def _fallback_qa_suggestions(hour_epoch: int) -> list[str]:
    pool = FALLBACK_QA_SUGGESTIONS
    start = (hour_epoch * 4) % len(pool)
    return [pool[(start + index) % len(pool)] for index in range(4)]


def _parse_qa_suggestions(text: str) -> list[str]:
    items: list[str] = []
    for raw_line in (text or "").splitlines():
        line = raw_line.strip()
        if not line:
            continue
        line = re.sub(r"^(?:[-*•·]|\d+[.、:：)])\s*", "", line)
        line = line.strip("\"'“”‘’「」『』 ")
        line = line[:40].strip().rstrip("。；;.")
        if len(line) < 5:
            continue
        if not line.endswith(("？", "?")):
            line += "？"
        if line in items:
            continue
        items.append(line)
        if len(items) >= 4:
            break
    return items


@router.get("/qa/suggestions", response_model=QaSuggestionsOut)
async def qa_suggestions(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> QaSuggestionsOut:
    """按小时缓存的默认推荐问题：仅在用户触发请求时生成，未触发不会变化。"""
    ensure_ai_enabled(user)
    global _suggestion_cache_hour, _suggestion_cache_items, _suggestion_cache_source
    hour_key, hour_epoch = _hour_bucket()
    async with _suggestion_lock:
        if _suggestion_cache_hour == hour_key and _suggestion_cache_items:
            return QaSuggestionsOut(
                hour=hour_key,
                items=list(_suggestion_cache_items),
                source=_suggestion_cache_source,
            )
        items: list[str] = []
        source = "fallback"
        if settings.llm_ready:
            record_ai_usage(db, user.id, "qa_suggestions", settings.llm_model or None)
            db.commit()
            messages = [
                {
                    "role": "system",
                    "content": "你是一位软考高级信息系统项目管理师备考助教。只输出问题列表，不要解释。",
                },
                {
                    "role": "user",
                    "content": (
                        "请生成 4 个用户学习软考高项时可能向知识库提问的快捷问题，"
                        "覆盖不同章节或知识领域（如范围、进度、成本、质量、资源、沟通、风险、采购、干系人、绩效域、配置变更、法规等），"
                        "每次尽量换不同角度。每个问题 10-30 字，口语化自然，以问号结尾；"
                        "每行一个，不要编号，不要引号，不要任何额外说明。"
                    ),
                },
            ]
            try:
                content = await complete_chat(messages, temperature=0.95, max_tokens=220)
                items = _parse_qa_suggestions(content)
            except LLMError as exc:
                logger.warning("AI 推荐问题生成失败，使用内置问题：%s", exc)
                items = []
            if items:
                source = "ai"
        if not items:
            items = _fallback_qa_suggestions(hour_epoch)
            source = "fallback"
        _suggestion_cache_hour = hour_key
        _suggestion_cache_items = items
        _suggestion_cache_source = source
        return QaSuggestionsOut(hour=hour_key, items=list(items), source=source)


@router.get("/conversations", response_model=list[ConversationOut])
def list_conversations(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ConversationOut]:
    rows = db.scalars(
        select(Conversation)
        .where(Conversation.user_id == user.id)
        .order_by(Conversation.updated_at.desc(), Conversation.id.desc())
    ).all()
    return [ConversationOut.model_validate(item) for item in rows]


@router.get("/conversations/{conversation_id}", response_model=ConversationDetail)
def get_conversation(
    conversation_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ConversationDetail:
    conv = db.get(Conversation, conversation_id)
    if conv is None or conv.user_id != user.id:
        raise HTTPException(status_code=404, detail="会话不存在")
    messages = db.scalars(
        select(Message)
        .where(Message.conversation_id == conv.id)
        .order_by(Message.id, Message.id)
    ).all()
    return ConversationDetail(
        conversation=ConversationOut.model_validate(conv),
        messages=[MessageOut.model_validate(item) for item in messages],
    )


@router.delete("/conversations/{conversation_id}")
def delete_conversation(
    conversation_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    conv = db.get(Conversation, conversation_id)
    if conv is None or conv.user_id != user.id:
        raise HTTPException(status_code=404, detail="会话不存在")
    db.execute(delete(Message).where(Message.conversation_id == conv.id))
    db.delete(conv)
    db.commit()
    return {"ok": True}


@router.post("/qa/stream")
def qa_stream(
    payload: QaRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> StreamingResponse:
    ensure_ai_enabled(user)
    question = payload.question.strip()
    if not question:
        raise HTTPException(status_code=400, detail="问题不能为空")

    chapter_id: int | None = None
    if payload.chapter_code:
        chapter = db.scalar(select(Chapter).where(Chapter.code == payload.chapter_code))
        if chapter is None:
            raise HTTPException(status_code=404, detail="章节不存在")
        chapter_id = chapter.id

    if payload.conversation_id:
        conv = db.get(Conversation, payload.conversation_id)
        if conv is None or conv.user_id != user.id:
            raise HTTPException(status_code=404, detail="会话不存在")
        if payload.chapter_code:
            conv.chapter_id = chapter_id
        else:
            chapter_id = conv.chapter_id
    else:
        title = question[:40] + ("…" if len(question) > 40 else "")
        conv = Conversation(user_id=user.id, title=title, chapter_id=chapter_id)
        db.add(conv)
        db.flush()

    user_msg = Message(conversation_id=conv.id, role="user", content=question)
    db.add(user_msg)
    db.flush()
    history = list(
        reversed(
            db.scalars(
                select(Message)
                .where(Message.conversation_id == conv.id, Message.id < user_msg.id)
                .order_by(Message.id.desc())
                .limit(8)
            ).all()
        )
    )
    conv.updated_at = utcnow()
    record_ai_usage(db, user.id, "qa", settings.llm_model or None, question)
    db.commit()
    conversation_id = conv.id

    async def event_generator():
        answer_parts: list[str] = []
        session = SessionLocal()
        try:
            chunks = retrieve_for_rag(
                session, question, chapter_id, top_k=settings.rag_top_k
            )
            citations = build_citations(chunks)
            yield sse_event(
                "citations",
                {"citations": citations, "conversation_id": conversation_id},
            )
            if not chunks:
                text = (
                    "知识库中未找到与该问题直接相关的内容。"
                    "可以换一种问法，或切换/取消章节范围后再试。"
                )
                answer_parts.append(text)
                yield sse_event("token", {"t": text})
            else:
                messages = build_messages(question, chunks, history)
                try:
                    async for delta in stream_chat(messages):
                        answer_parts.append(delta)
                        yield sse_event("token", {"t": delta})
                except LLMError as exc:
                    yield sse_event(
                        "error",
                        {"message": str(exc), "conversation_id": conversation_id},
                    )
                    return

            answer = "".join(answer_parts).strip()
            if not answer:
                yield sse_event("done", {"conversation_id": conversation_id})
                return

            assistant_msg = Message(
                conversation_id=conversation_id,
                role="assistant",
                content=answer,
                citations=citations,
                model=settings.llm_model or None,
            )
            session.add(assistant_msg)
            conv_row = session.get(Conversation, conversation_id)
            if conv_row is not None:
                conv_row.updated_at = utcnow()
            session.commit()
            yield sse_event(
                "done",
                {
                    "conversation_id": conversation_id,
                    "message_id": assistant_msg.id,
                },
            )
        except Exception as exc:  # noqa: BLE001
            yield sse_event(
                "error",
                {"message": f"服务端错误：{exc}", "conversation_id": conversation_id},
            )
        finally:
            session.close()

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
