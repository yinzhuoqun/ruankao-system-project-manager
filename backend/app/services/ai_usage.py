from sqlalchemy.orm import Session

from app.db.models import AiUsageLog, utcnow


def record_ai_usage(
    db: Session, user_id: int, scene: str, model: str | None = None, detail: str = ""
) -> None:
    """写入一条 AI 使用记录，由调用方负责提交事务。"""
    db.add(
        AiUsageLog(
            user_id=user_id,
            scene=scene,
            model=model or None,
            detail=(detail or "")[:255],
            created_at=utcnow(),
        )
    )
