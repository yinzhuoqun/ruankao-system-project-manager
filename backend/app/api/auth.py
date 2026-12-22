from datetime import datetime, time, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.core.config import settings
from app.core.security import create_access_token, hash_password, verify_password
from app.db.models import User
from app.schemas.auth import LoginRequest, RegisterRequest, TokenResponse, UserOut

router = APIRouter(prefix="/auth", tags=["auth"])


def _client_ip(request: Request) -> str:
    """取真实客户端 IP：Caddy 反代会把客户端地址追加到 X-Forwarded-For 末尾。"""
    forwarded = request.headers.get("x-forwarded-for", "")
    if forwarded:
        return forwarded.split(",")[-1].strip()
    return request.client.host if request.client else ""


def _day_start_utc() -> datetime:
    """按配置时区切分的「今天 0 点」，换算成库里存储的 UTC 时间。"""
    offset = timedelta(hours=settings.register_tz_offset_hours)
    local_now = datetime.now(timezone.utc).replace(tzinfo=None) + offset
    return datetime.combine(local_now.date(), time.min) - offset


def _check_register_quota(db: Session, ip: str) -> None:
    day_start = _day_start_utc()
    if settings.register_daily_limit > 0:
        total = db.scalar(
            select(func.count(User.id)).where(User.created_at >= day_start)
        ) or 0
        if total >= settings.register_daily_limit:
            raise HTTPException(
                status_code=429,
                detail=f"今日注册名额已满（{settings.register_daily_limit} 个/天），请明天再试",
            )
    if settings.register_ip_daily_limit > 0 and ip:
        used = db.scalar(
            select(func.count(User.id)).where(
                User.created_at >= day_start, User.register_ip == ip
            )
        ) or 0
        if used >= settings.register_ip_daily_limit:
            raise HTTPException(
                status_code=429, detail="该 IP 今日已注册过账号，请明天再试"
            )


@router.post("/register", response_model=TokenResponse)
def register(
    payload: RegisterRequest, request: Request, db: Session = Depends(get_db)
) -> TokenResponse:
    ip = _client_ip(request)
    exists = db.scalar(select(User).where(User.username == payload.username))
    if exists is not None:
        raise HTTPException(status_code=400, detail="用户名已被注册")
    _check_register_quota(db, ip)
    user = User(
        username=payload.username,
        password_hash=hash_password(payload.password),
        register_ip=ip or None,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    token = create_access_token(user.id, user.username)
    return TokenResponse(access_token=token, user=UserOut.model_validate(user))


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)) -> TokenResponse:
    username = payload.username.strip()
    user = db.scalar(select(User).where(User.username == username))
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=400, detail="用户名或密码错误")
    token = create_access_token(user.id, user.username)
    return TokenResponse(access_token=token, user=UserOut.model_validate(user))


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)) -> UserOut:
    return UserOut.model_validate(user)
