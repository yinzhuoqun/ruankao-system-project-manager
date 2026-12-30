"""案例题自评清单：解析案例分析小节并提供要点勾选。"""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.db.models import Chapter, Document, Section, User, UserCaseCheck
from app.schemas.cases import (
    CaseCheckIn,
    CaseCheckOut,
    CaseOut,
    CasePointOut,
    CaseQuestionOut,
)
from app.services.cases import case_uid, parse_case

router = APIRouter(prefix="/cases", tags=["cases"])


@router.get("", response_model=list[CaseOut])
def list_cases(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[CaseOut]:
    """汇总学习内容中的案例分析题及其参考答案要点。"""
    rows = db.execute(
        select(Section, Document, Chapter)
        .join(Document, Document.id == Section.document_id)
        .outerjoin(Chapter, Chapter.id == Document.chapter_id)
        .where(Document.category == "learning")
        .order_by(Document.sort_order, Section.sort_order, Section.id)
    ).all()
    result: list[CaseOut] = []
    for section, document, chapter in rows:
        if "案例" not in (section.title or ""):
            continue
        parsed = parse_case(section.content_md)
        if parsed is None:
            continue
        result.append(
            CaseOut(
                uid=case_uid(document.id, section.id),
                section_id=section.id,
                document_id=document.id,
                document_title=document.title,
                day=document.day,
                chapter_code=chapter.code if chapter else None,
                chapter_title=chapter.title if chapter else None,
                title=section.title or "案例分析",
                background=parsed.background,
                questions=[
                    CaseQuestionOut(number=question.number, text=question.text)
                    for question in parsed.questions
                ],
                points=[
                    CasePointOut(
                        index=index,
                        question_number=point.question_number,
                        text=point.text,
                    )
                    for index, point in enumerate(parsed.points)
                ],
            )
        )
    return result


@router.get("/checks", response_model=list[CaseCheckOut])
def list_case_checks(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[CaseCheckOut]:
    rows = db.scalars(
        select(UserCaseCheck)
        .where(UserCaseCheck.user_id == user.id)
        .order_by(UserCaseCheck.case_uid, UserCaseCheck.point_index)
    ).all()
    return [
        CaseCheckOut(case_uid=row.case_uid, point_index=row.point_index) for row in rows
    ]


@router.put("/{case_uid}/checks")
def set_case_check(
    case_uid: str,
    payload: CaseCheckIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    if not case_uid:
        raise HTTPException(status_code=400, detail="案例标识不能为空")
    if not payload.checked:
        db.execute(
            delete(UserCaseCheck).where(
                UserCaseCheck.user_id == user.id,
                UserCaseCheck.case_uid == case_uid,
                UserCaseCheck.point_index == payload.point_index,
            )
        )
        db.commit()
        return {"ok": True}

    def _upsert() -> None:
        row = db.scalar(
            select(UserCaseCheck).where(
                UserCaseCheck.user_id == user.id,
                UserCaseCheck.case_uid == case_uid,
                UserCaseCheck.point_index == payload.point_index,
            )
        )
        if row is None:
            db.add(
                UserCaseCheck(
                    user_id=user.id,
                    case_uid=case_uid,
                    point_index=payload.point_index,
                )
            )
        db.commit()

    try:
        _upsert()
    except IntegrityError:
        db.rollback()
        _upsert()
    return {"ok": True}
