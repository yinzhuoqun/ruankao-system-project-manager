import hashlib
import logging
import re
import secrets
from datetime import datetime, time, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.api.deps import bearer_scheme, ensure_ai_enabled, get_current_user, get_db
from app.core.config import settings
from app.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)
from app.db.models import EmailVerification, User, utcnow
from app.schemas.auth import (
    ChangePasswordRequest,
    GoalSuggestionsOut,
    LoginRequest,
    RegisterRequest,
    ResetPasswordRequest,
    SendEmailCodeRequest,
    SetEmailRequest,
    SetGoalRequest,
    TokenResponse,
    UserOut,
)
from app.services.ai_usage import record_ai_usage
from app.services.llm import LLMError, complete_chat
from app.services.mail import send_verify_code_email

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/auth", tags=["auth"])

PURPOSE_LABELS = {
    "register": "注册账号",
    "bind_email": "补填邮箱",
    "reset_password": "重置密码",
}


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


def _hash_code(email: str, purpose: str, code: str) -> str:
    return hashlib.sha256(f"{email}:{purpose}:{code}".encode("utf-8")).hexdigest()


def _check_code_send_limits(db: Session, email: str, ip: str) -> None:
    now = utcnow()
    latest = db.scalar(
        select(func.max(EmailVerification.created_at)).where(
            EmailVerification.email == email
        )
    )
    if (
        latest is not None
        and (now - latest).total_seconds() < settings.email_code_cooldown_seconds
    ):
        raise HTTPException(status_code=429, detail="验证码发送过于频繁，请稍后再试")
    day_start = _day_start_utc()
    if settings.email_code_daily_limit > 0:
        count = db.scalar(
            select(func.count(EmailVerification.id)).where(
                EmailVerification.email == email,
                EmailVerification.created_at >= day_start,
            )
        ) or 0
        if count >= settings.email_code_daily_limit:
            raise HTTPException(
                status_code=429, detail="该邮箱今日验证码发送次数已达上限，请明天再试"
            )
    if settings.email_code_ip_daily_limit > 0 and ip:
        count = db.scalar(
            select(func.count(EmailVerification.id)).where(
                EmailVerification.ip == ip,
                EmailVerification.created_at >= day_start,
            )
        ) or 0
        if count >= settings.email_code_ip_daily_limit:
            raise HTTPException(
                status_code=429, detail="当前网络今日发送验证码次数已达上限，请明天再试"
            )


def _verify_email_code(db: Session, email: str, purpose: str, code: str) -> None:
    record = db.scalar(
        select(EmailVerification)
        .where(
            EmailVerification.email == email,
            EmailVerification.purpose == purpose,
            EmailVerification.used_at.is_(None),
        )
        .order_by(EmailVerification.id.desc())
        .limit(1)
    )
    invalid = HTTPException(status_code=400, detail="验证码错误或已过期，请重新获取")
    now = utcnow()
    if (
        record is None
        or record.expires_at < now
        or record.attempts >= settings.email_code_max_attempts
    ):
        raise invalid
    if not secrets.compare_digest(record.code_hash, _hash_code(email, purpose, code)):
        record.attempts += 1
        db.commit()
        raise invalid
    record.used_at = now
    db.commit()


@router.post("/email-code")
def send_email_code(
    payload: SendEmailCodeRequest,
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> dict:
    """发送邮箱验证码：注册 / 补填邮箱 / 重置密码。"""
    email = payload.email.strip().lower()
    ip = _client_ip(request)

    if payload.purpose == "register":
        if db.scalar(select(User).where(User.email == email)) is not None:
            raise HTTPException(status_code=400, detail="邮箱已被注册")
        _check_register_quota(db, ip)
    elif payload.purpose == "bind_email":
        if credentials is None or not credentials.credentials:
            raise HTTPException(status_code=401, detail="请先登录")
        token_payload = decode_access_token(credentials.credentials)
        if not token_payload or not token_payload.get("sub"):
            raise HTTPException(status_code=401, detail="登录状态已失效，请重新登录")
        user = db.get(User, int(token_payload["sub"]))
        if user is None:
            raise HTTPException(status_code=401, detail="用户不存在")
        if user.email:
            raise HTTPException(status_code=400, detail="已绑定邮箱，不能重复设置")
        if db.scalar(select(User).where(User.email == email)) is not None:
            raise HTTPException(status_code=400, detail="邮箱已被占用")
    else:  # reset_password
        if db.scalar(select(User).where(User.email == email)) is None:
            raise HTTPException(status_code=400, detail="该邮箱未注册")

    _check_code_send_limits(db, email, ip)

    code = f"{secrets.randbelow(1000000):06d}"
    purpose_label = PURPOSE_LABELS[payload.purpose]
    try:
        send_verify_code_email(email, code, purpose_label)
    except Exception as exc:  # noqa: BLE001
        logger.warning("验证码邮件发送失败（%s）：%s", email, exc)
        raise HTTPException(
            status_code=503, detail="验证码邮件发送失败，请稍后重试"
        ) from exc

    now = utcnow()
    # 同一邮箱同一用途的旧验证码作废，只保留最新一条有效
    db.execute(
        update(EmailVerification)
        .where(
            EmailVerification.email == email,
            EmailVerification.purpose == payload.purpose,
            EmailVerification.used_at.is_(None),
        )
        .values(used_at=now)
    )
    db.add(
        EmailVerification(
            email=email,
            purpose=payload.purpose,
            code_hash=_hash_code(email, payload.purpose, code),
            ip=ip or None,
            expires_at=now + timedelta(minutes=settings.email_code_ttl_minutes),
            created_at=now,
        )
    )
    db.commit()
    return {"ok": True, "cooldown_seconds": settings.email_code_cooldown_seconds}


@router.post("/register", response_model=TokenResponse)
def register(
    payload: RegisterRequest, request: Request, db: Session = Depends(get_db)
) -> TokenResponse:
    ip = _client_ip(request)
    email = payload.email.strip().lower()
    exists = db.scalar(select(User).where(User.username == payload.username))
    if exists is not None:
        raise HTTPException(status_code=400, detail="用户名已被注册")
    if db.scalar(select(User).where(User.email == email)) is not None:
        raise HTTPException(status_code=400, detail="邮箱已被注册")
    _check_register_quota(db, ip)
    _verify_email_code(db, email, "register", payload.code)
    user = User(
        username=payload.username,
        email=email,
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
    if user.login_disabled:
        raise HTTPException(status_code=403, detail="该账号已被管理员禁止登录")
    user.last_seen_at = utcnow()
    db.commit()
    token = create_access_token(user.id, user.username)
    return TokenResponse(access_token=token, user=UserOut.model_validate(user))


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)) -> UserOut:
    return UserOut.model_validate(user)


@router.post("/email", response_model=UserOut)
def set_email(
    payload: SetEmailRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserOut:
    """老用户补填邮箱：仅在当前账号尚无邮箱、且验证码通过时可用。"""
    if user.email:
        raise HTTPException(status_code=400, detail="已绑定邮箱，不能重复设置")
    email = payload.email.strip().lower()
    if db.scalar(select(User).where(User.email == email)) is not None:
        raise HTTPException(status_code=400, detail="邮箱已被占用")
    _verify_email_code(db, email, "bind_email", payload.code)
    user.email = email
    db.commit()
    db.refresh(user)
    return UserOut.model_validate(user)


@router.post("/reset-password")
def reset_password(payload: ResetPasswordRequest, db: Session = Depends(get_db)) -> dict:
    """通过邮箱验证码重置密码（忘记密码）。"""
    email = payload.email.strip().lower()
    user = db.scalar(select(User).where(User.email == email))
    if user is None:
        raise HTTPException(status_code=400, detail="该邮箱未注册")
    _verify_email_code(db, email, "reset_password", payload.code)
    user.password_hash = hash_password(payload.new_password)
    db.commit()
    return {"ok": True}


@router.post("/goal", response_model=UserOut)
def set_goal(
    payload: SetGoalRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserOut:
    """设置学习目标 / 鼓励语（展示在学习排行榜）。"""
    user.goal = payload.goal.strip()
    db.commit()
    db.refresh(user)
    return UserOut.model_validate(user)


FALLBACK_GOAL_SUGGESTIONS = [
    "每天进步一点点，稳扎稳打过高项",
    "把考点变成底气，把坚持变成习惯",
    "今天多学一页，考场多一分从容",
    "日拱一卒，功不唐捐，高项必过",
]


def _parse_goal_suggestions(text: str) -> list[str]:
    results: list[str] = []
    for raw_line in (text or "").splitlines():
        line = raw_line.strip()
        if not line:
            continue
        line = re.sub(r"^(?:[-*•·]|\d+[.、)])\s*", "", line)
        line = line.strip("\"'“”‘’「」『』 ")
        line = line[:60].strip()
        if len(line) < 4 or line in results:
            continue
        results.append(line)
        if len(results) >= 4:
            break
    return results


@router.post("/goal/suggestions", response_model=GoalSuggestionsOut)
async def goal_suggestions(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> GoalSuggestionsOut:
    """AI 生成几句适合备考场景的学习目标 / 鼓励语，未配置大模型时使用内置文案。"""
    ensure_ai_enabled(user)
    items: list[str] = []
    if settings.llm_ready:
        record_ai_usage(db, user.id, "goal_suggestions", settings.llm_model or None)
        db.commit()
        messages = [
            {
                "role": "system",
                "content": "你是一位温柔而务实的软考高级信息系统项目管理师备考教练。只输出结果，不要解释。",
            },
            {
                "role": "user",
                "content": (
                    "请生成 4 句适合展示在学习排行榜上的中文学习目标或鼓励语，"
                    "面向正在备考软考高项的用户。每句 10-24 个字，积极真诚、口语化、不浮夸，"
                    "不要使用表情符号；每行一句，不要编号，不要加引号。"
                ),
            },
        ]
        try:
            content = await complete_chat(messages, temperature=0.85, max_tokens=220)
            items = _parse_goal_suggestions(content)
        except LLMError as exc:
            logger.warning("AI 鼓励语生成失败，使用内置文案：%s", exc)
            items = []
    source = "ai" if items else "fallback"
    if not items:
        items = list(FALLBACK_GOAL_SUGGESTIONS)
    return GoalSuggestionsOut(items=items, source=source)


@router.post("/change-password")
def change_password(
    payload: ChangePasswordRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    if not verify_password(payload.old_password, user.password_hash):
        raise HTTPException(status_code=400, detail="当前密码不正确")
    if payload.old_password == payload.new_password:
        raise HTTPException(status_code=400, detail="新密码不能与当前密码相同")
    user.password_hash = hash_password(payload.new_password)
    db.commit()
    return {"ok": True}
