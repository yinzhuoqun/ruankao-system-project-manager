from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_admin_user, get_db
from app.db.models import AiUsageLog, Conversation, Message, User
from app.schemas.admin import AdminUserOut, AdminUserUpdate, AiUsageLogOut

router = APIRouter(prefix="/admin", tags=["admin"])


def _build_user_outs(db: Session, users: list[User]) -> list[AdminUserOut]:
    user_ids = [item.id for item in users]
    scene_counts: dict[int, dict[str, int]] = {}
    last_ai: dict[int, object] = {}
    if user_ids:
        rows = db.execute(
            select(
                AiUsageLog.user_id,
                AiUsageLog.scene,
                func.count(AiUsageLog.id).label("cnt"),
                func.max(AiUsageLog.created_at).label("last_at"),
            )
            .where(AiUsageLog.user_id.in_(user_ids))
            .group_by(AiUsageLog.user_id, AiUsageLog.scene)
        ).all()
        for user_id, scene, cnt, last_at in rows:
            scene_counts.setdefault(user_id, {})[scene] = int(cnt)
            prev = last_ai.get(user_id)
            if prev is None or (last_at is not None and last_at > prev):
                last_ai[user_id] = last_at

    conv_counts = dict(
        db.execute(
            select(Conversation.user_id, func.count(Conversation.id))
            .where(Conversation.user_id.in_(user_ids))
            .group_by(Conversation.user_id)
        ).all()
    ) if user_ids else {}
    msg_counts = dict(
        db.execute(
            select(Conversation.user_id, func.count(Message.id))
            .join(Message, Message.conversation_id == Conversation.id)
            .where(Conversation.user_id.in_(user_ids))
            .group_by(Conversation.user_id)
        ).all()
    ) if user_ids else {}

    results: list[AdminUserOut] = []
    for item in users:
        counts = scene_counts.get(item.id, {})
        results.append(
            AdminUserOut(
                id=item.id,
                username=item.username,
                email=item.email,
                goal=item.goal or "",
                created_at=item.created_at,
                last_seen_at=item.last_seen_at,
                is_admin=bool(item.is_admin),
                login_disabled=bool(item.login_disabled),
                ai_disabled=bool(item.ai_disabled),
                ai_call_count=sum(counts.values()),
                ai_scene_counts=counts,
                last_ai_at=last_ai.get(item.id),
                conversation_count=int(conv_counts.get(item.id, 0)),
                message_count=int(msg_counts.get(item.id, 0)),
            )
        )
    return results


@router.get("/users", response_model=list[AdminUserOut])
def list_users(
    _admin: User = Depends(get_admin_user),
    db: Session = Depends(get_db),
) -> list[AdminUserOut]:
    users = list(db.scalars(select(User).order_by(User.id)).all())
    return _build_user_outs(db, users)


@router.patch("/users/{user_id}", response_model=AdminUserOut)
def update_user(
    user_id: int,
    payload: AdminUserUpdate,
    admin: User = Depends(get_admin_user),
    db: Session = Depends(get_db),
) -> AdminUserOut:
    target = db.get(User, user_id)
    if target is None:
        raise HTTPException(status_code=404, detail="用户不存在")
    if payload.is_admin is not None and payload.is_admin != bool(target.is_admin):
        if target.id == admin.id:
            raise HTTPException(status_code=400, detail="不能修改自己的管理员权限")
        target.is_admin = payload.is_admin
    if target.is_admin and (payload.login_disabled or payload.ai_disabled):
        raise HTTPException(status_code=400, detail="不能禁用管理员账号")
    if payload.login_disabled is not None:
        target.login_disabled = payload.login_disabled
    if payload.ai_disabled is not None:
        target.ai_disabled = payload.ai_disabled
    db.commit()
    db.refresh(target)
    return _build_user_outs(db, [target])[0]


@router.get("/ai-usage", response_model=list[AiUsageLogOut])
def list_ai_usage(
    user_id: int | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    _admin: User = Depends(get_admin_user),
    db: Session = Depends(get_db),
) -> list[AiUsageLogOut]:
    stmt = (
        select(AiUsageLog, User.username)
        .join(User, User.id == AiUsageLog.user_id)
        .order_by(AiUsageLog.created_at.desc(), AiUsageLog.id.desc())
        .limit(limit)
    )
    if user_id is not None:
        stmt = stmt.where(AiUsageLog.user_id == user_id)
    rows = db.execute(stmt).all()
    return [
        AiUsageLogOut(
            id=log.id,
            user_id=log.user_id,
            username=username,
            scene=log.scene,
            model=log.model,
            detail=log.detail or "",
            created_at=log.created_at,
        )
        for log, username in rows
    ]
