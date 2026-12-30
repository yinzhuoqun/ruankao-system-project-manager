from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.db.models import Chapter, Document, Section, User, UserNote
from app.schemas.notes import (
    CATEGORY_COLORS,
    UserNoteCreate,
    UserNoteListItemOut,
    UserNoteOut,
    UserNoteUpdate,
)

router = APIRouter(tags=["notes"])


def get_owned_note(db: Session, note_id: int, user: User) -> UserNote:
    note = db.scalar(
        select(UserNote).where(
            UserNote.id == note_id,
            UserNote.user_id == user.id,
        )
    )
    if note is None:
        raise HTTPException(status_code=404, detail="笔记不存在")
    return note


@router.get("/notes", response_model=list[UserNoteListItemOut])
def list_my_notes(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[UserNoteListItemOut]:
    """我的笔记：聚合当前账号的全部笔记，附带来源文档与章节信息。"""
    rows = db.execute(
        select(UserNote, Document, Chapter, Section)
        .join(Document, Document.id == UserNote.document_id)
        .outerjoin(Chapter, Chapter.id == Document.chapter_id)
        .outerjoin(Section, Section.id == UserNote.section_id)
        .where(UserNote.user_id == user.id)
        .order_by(UserNote.updated_at.desc(), UserNote.id.desc())
    ).all()
    return [
        UserNoteListItemOut(
            **UserNoteOut.model_validate(note).model_dump(),
            document_title=document.title,
            day=document.day,
            chapter_code=chapter.code if chapter else None,
            chapter_title=chapter.title if chapter else None,
            section_title=section.title if section else None,
        )
        for note, document, chapter, section in rows
    ]


@router.get("/documents/{document_id}/notes", response_model=list[UserNoteOut])
def list_document_notes(
    document_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[UserNoteOut]:
    if db.get(Document, document_id) is None:
        raise HTTPException(status_code=404, detail="文档不存在")
    rows = db.scalars(
        select(UserNote)
        .where(UserNote.document_id == document_id, UserNote.user_id == user.id)
        .order_by(UserNote.start_offset, UserNote.id)
    ).all()
    return [UserNoteOut.model_validate(row) for row in rows]


@router.post(
    "/documents/{document_id}/notes",
    response_model=UserNoteOut,
    status_code=status.HTTP_201_CREATED,
)
def create_document_note(
    document_id: int,
    payload: UserNoteCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserNoteOut:
    doc = db.get(Document, document_id)
    if doc is None:
        raise HTTPException(status_code=404, detail="文档不存在")
    if payload.section_id is not None:
        section = db.get(Section, payload.section_id)
        if section is None or section.document_id != doc.id:
            raise HTTPException(status_code=400, detail="小节不属于当前文档")
    note = UserNote(
        user_id=user.id,
        document_id=doc.id,
        section_id=payload.section_id,
        start_offset=payload.start_offset,
        end_offset=payload.end_offset,
        quote=payload.quote,
        note=payload.note.strip(),
        color=CATEGORY_COLORS[payload.category],
        category=payload.category,
    )
    db.add(note)
    db.commit()
    db.refresh(note)
    return UserNoteOut.model_validate(note)


@router.patch("/notes/{note_id}", response_model=UserNoteOut)
def update_note(
    note_id: int,
    payload: UserNoteUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserNoteOut:
    note = get_owned_note(db, note_id, user)
    if payload.note is not None:
        note.note = payload.note.strip()
    if payload.category is not None:
        note.category = payload.category
        note.color = CATEGORY_COLORS[payload.category]
    db.commit()
    db.refresh(note)
    return UserNoteOut.model_validate(note)


@router.delete("/notes/{note_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_note(
    note_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    note = get_owned_note(db, note_id, user)
    db.delete(note)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
