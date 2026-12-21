from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.core.config import settings
from app.db.base import SessionLocal
from app.db.models import Chapter, Conversation, Message, User, utcnow
from app.schemas.qa import (
    ConversationDetail,
    ConversationOut,
    MessageOut,
    QaRequest,
)
from app.services.llm import LLMError, stream_chat
from app.services.rag import build_citations, build_messages, sse_event
from app.services.retrieval import retrieve_for_rag

router = APIRouter(tags=["qa"])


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
