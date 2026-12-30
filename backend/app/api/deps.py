from collections.abc import Generator

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.security import decode_access_token
from app.db.base import SessionLocal
from app.db.models import User, utcnow

bearer_scheme = HTTPBearer(auto_error=False)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    if credentials is None or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="请先登录"
        )
    payload = decode_access_token(credentials.credentials)
    if not payload or not payload.get("sub"):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="登录状态已失效，请重新登录"
        )
    user = db.get(User, int(payload["sub"]))
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="用户不存在"
        )
    if user.login_disabled:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="该账号已被管理员禁止登录"
        )
    # 记录最近来访时间，60 秒内不重复写库
    now = utcnow()
    if user.last_seen_at is None or (now - user.last_seen_at).total_seconds() >= 60:
        user.last_seen_at = now
        db.commit()
    return user


def get_current_user_optional(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User | None:
    """游客可访问的只读接口：有有效 token 返回用户，否则按游客处理。"""
    if credentials is None or not credentials.credentials:
        return None
    payload = decode_access_token(credentials.credentials)
    if not payload or not payload.get("sub"):
        return None
    user = db.get(User, int(payload["sub"]))
    if user is None or user.login_disabled:
        return None
    now = utcnow()
    if user.last_seen_at is None or (now - user.last_seen_at).total_seconds() >= 60:
        user.last_seen_at = now
        db.commit()
    return user


def get_admin_user(user: User = Depends(get_current_user)) -> User:
    if not user.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="仅管理员可访问站点管理"
        )
    return user


def ensure_ai_enabled(user: User) -> None:
    if user.ai_disabled:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="该账号已被管理员禁止使用 AI 功能"
        )
