from datetime import date, datetime, timezone

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    SmallInteger,
    String,
    UniqueConstraint,
)
from sqlalchemy.dialects.mysql import MEDIUMTEXT, VARBINARY
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    email: Mapped[str | None] = mapped_column(String(255), unique=True, nullable=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    register_ip: Mapped[str | None] = mapped_column(String(45), nullable=True)
    # 学习目标 / 自我鼓励语，展示在学习排行榜
    goal: Mapped[str] = mapped_column(String(60), default="", nullable=False)
    # 站点管理：管理员权限与禁止用户登录 / 禁止使用 AI
    is_admin: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    login_disabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    ai_disabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    # 用户最近一次访问站点的时间
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)


class AiUsageLog(Base):
    """AI 使用记录：按用户记录调用 AI 的场景，用于站点管理查看。"""

    __tablename__ = "ai_usage_logs"
    __table_args__ = (
        Index("ix_ai_usage_logs_user_created", "user_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    # qa / qa_suggestions / goal_suggestions
    scene: Mapped[str] = mapped_column(String(32), nullable=False)
    model: Mapped[str | None] = mapped_column(String(128), nullable=True)
    detail: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)


class EmailVerification(Base):
    """邮箱验证码：注册 / 补填邮箱 / 重置密码，只存哈希并限制尝试次数。"""

    __tablename__ = "email_verifications"
    __table_args__ = (
        Index("ix_email_verifications_email_purpose", "email", "purpose"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    email: Mapped[str] = mapped_column(String(255), nullable=False)
    # register / bind_email / reset_password
    purpose: Mapped[str] = mapped_column(String(32), nullable=False)
    code_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    attempts: Mapped[int] = mapped_column(SmallInteger, default=0, nullable=False)
    ip: Mapped[str | None] = mapped_column(String(45), nullable=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    used_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)


class Chapter(Base):
    __tablename__ = "chapters"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(16), unique=True, nullable=False)
    title: Mapped[str] = mapped_column(String(128), nullable=False)
    part: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    importance: Mapped[int] = mapped_column(SmallInteger, default=2, nullable=False)
    day_from: Mapped[int | None] = mapped_column(Integer, nullable=True)
    day_to: Mapped[int | None] = mapped_column(Integer, nullable=True)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    summary_md: Mapped[str | None] = mapped_column(MEDIUMTEXT, nullable=True)


class Document(Base):
    __tablename__ = "documents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    source_path: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    # learning / reference / comparison / plan / special
    category: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    day: Mapped[int | None] = mapped_column(Integer, nullable=True)
    chapter_id: Mapped[int | None] = mapped_column(
        ForeignKey("chapters.id"), nullable=True, index=True
    )
    intro_md: Mapped[str | None] = mapped_column(MEDIUMTEXT, nullable=True)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    char_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=utcnow, onupdate=utcnow, nullable=False
    )


class Section(Base):
    __tablename__ = "sections"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    document_id: Mapped[int] = mapped_column(
        ForeignKey("documents.id", ondelete="CASCADE"), index=True, nullable=False
    )
    parent_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    level: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    breadcrumb: Mapped[str] = mapped_column(String(512), nullable=False)
    content_md: Mapped[str] = mapped_column(MEDIUMTEXT, nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)


class Chunk(Base):
    __tablename__ = "chunks"
    __table_args__ = (
        Index(
            "ft_chunks_content",
            "content",
            mysql_prefix="FULLTEXT",
            mysql_with_parser="ngram",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    document_id: Mapped[int] = mapped_column(
        ForeignKey("documents.id", ondelete="CASCADE"), index=True, nullable=False
    )
    section_id: Mapped[int] = mapped_column(
        ForeignKey("sections.id", ondelete="CASCADE"), index=True, nullable=False
    )
    chapter_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    chunk_index: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    content: Mapped[str] = mapped_column(MEDIUMTEXT, nullable=False)
    breadcrumb: Mapped[str] = mapped_column(String(512), nullable=False)
    tags: Mapped[list | None] = mapped_column(JSON, nullable=True)
    char_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    embedding: Mapped[bytes | None] = mapped_column(VARBINARY(8192), nullable=True)
    embedding_model: Mapped[str | None] = mapped_column(String(128), nullable=True)
    embedding_dim: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)


class Highlight(Base):
    __tablename__ = "highlights"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    document_id: Mapped[int] = mapped_column(
        ForeignKey("documents.id", ondelete="CASCADE"), index=True, nullable=False
    )
    section_id: Mapped[int] = mapped_column(
        ForeignKey("sections.id", ondelete="CASCADE"), index=True, nullable=False
    )
    chapter_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    type: Mapped[str] = mapped_column(String(16), index=True, nullable=False)
    content: Mapped[str] = mapped_column(MEDIUMTEXT, nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)


class UserHighlightMark(Base):
    """速记点掌握状态：按账号记录已掌握 / 不熟，用于背诵模式。"""

    __tablename__ = "user_highlight_marks"
    __table_args__ = (
        UniqueConstraint(
            "user_id", "highlight_id", name="uq_user_highlight_marks_user_highlight"
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    highlight_id: Mapped[int] = mapped_column(
        ForeignKey("highlights.id", ondelete="CASCADE"), index=True, nullable=False
    )
    # known：已掌握；unclear：不熟
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=utcnow, onupdate=utcnow, nullable=False
    )


class UserNote(Base):
    """用户笔记：按账号记录文档中选中文字的颜色标注与笔记内容。"""

    __tablename__ = "user_notes"
    __table_args__ = (
        Index("ix_user_notes_user_document", "user_id", "document_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    document_id: Mapped[int] = mapped_column(
        ForeignKey("documents.id", ondelete="CASCADE"), index=True, nullable=False
    )
    # 为空表示文档开头的导语部分
    section_id: Mapped[int | None] = mapped_column(
        ForeignKey("sections.id", ondelete="CASCADE"), index=True, nullable=True
    )
    # 选区在所属小节渲染后纯文本中的起止偏移
    start_offset: Mapped[int] = mapped_column(Integer, nullable=False)
    end_offset: Mapped[int] = mapped_column(Integer, nullable=False)
    quote: Mapped[str] = mapped_column(String(1000), nullable=False)
    note: Mapped[str] = mapped_column(String(2000), default="", nullable=False)
    color: Mapped[str] = mapped_column(String(16), default="yellow", nullable=False)
    # 考点 / 必备 / 易错 / 疑问 / 待复习 / 其他
    category: Mapped[str] = mapped_column(String(16), default="考点", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=utcnow, onupdate=utcnow, nullable=False
    )


class StudyLog(Base):
    """学习时长：按用户 + 文档 + 日期累计，用于个人统计与学习排行榜。"""

    __tablename__ = "study_logs"
    __table_args__ = (
        UniqueConstraint("user_id", "document_id", "study_date", name="uq_study_logs_user_doc_date"),
        Index("ix_study_logs_study_date", "study_date"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    document_id: Mapped[int] = mapped_column(
        ForeignKey("documents.id", ondelete="CASCADE"), index=True, nullable=False
    )
    study_date: Mapped[date] = mapped_column(Date, nullable=False)
    duration_seconds: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=utcnow, onupdate=utcnow, nullable=False
    )


class UserDocumentProgress(Base):
    """阅读进度：按用户记录每篇文档上次阅读到的位置，下次打开自动恢复。"""

    __tablename__ = "user_document_progress"
    __table_args__ = (
        UniqueConstraint(
            "user_id", "document_id", name="uq_user_document_progress_user_doc"
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    document_id: Mapped[int] = mapped_column(
        ForeignKey("documents.id", ondelete="CASCADE"), index=True, nullable=False
    )
    # 阅读线所在小节，小节被删除时置空，回退用整篇比例定位
    section_id: Mapped[int | None] = mapped_column(
        ForeignKey("sections.id", ondelete="SET NULL"), nullable=True
    )
    # 阅读线在小节内的相对位置（0~1）
    section_ratio: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    # 整篇文档的相对滚动进度（0~1）
    document_ratio: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=utcnow, onupdate=utcnow, nullable=False
    )


class UserQuizAnswer(Base):
    """练习答题记录：每用户每题仅保留最近一次作答，用于错题本与练习进度恢复。"""

    __tablename__ = "user_quiz_answers"
    __table_args__ = (
        UniqueConstraint("user_id", "question_uid", name="uq_user_quiz_answers_user_question"),
        Index("ix_user_quiz_answers_user_correct", "user_id", "is_correct"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    # 题目标识：文档 + 题号 + 题干哈希，内容变动后旧记录自动失效
    question_uid: Mapped[str] = mapped_column(String(40), nullable=False)
    document_id: Mapped[int] = mapped_column(
        ForeignKey("documents.id", ondelete="CASCADE"), index=True, nullable=False
    )
    selected: Mapped[str] = mapped_column(String(8), nullable=False)
    is_correct: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    answered_at: Mapped[datetime] = mapped_column(
        DateTime, default=utcnow, onupdate=utcnow, nullable=False
    )


class UserCaseCheck(Base):
    """案例要点自评：按账号记录已覆盖的答题要点。"""

    __tablename__ = "user_case_checks"
    __table_args__ = (
        UniqueConstraint(
            "user_id", "case_uid", "point_index", name="uq_user_case_checks_user_case_point"
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    case_uid: Mapped[str] = mapped_column(String(40), index=True, nullable=False)
    point_index: Mapped[int] = mapped_column(Integer, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=utcnow, onupdate=utcnow, nullable=False
    )


class QuizQuestion(Base):
    """模考题库：教材解析题与 AI 生成题统一存放，模考从本表抽题。"""

    __tablename__ = "quiz_questions"
    __table_args__ = (
        Index("ix_quiz_questions_chapter_source", "chapter_id", "source"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    # 题目指纹：教材题为 document+number+stem 哈希，AI 题为题干内容哈希
    uid: Mapped[str] = mapped_column(String(40), unique=True, nullable=False)
    # digest：教材练习解析；ai：大模型生成
    source: Mapped[str] = mapped_column(String(16), default="digest", nullable=False)
    document_id: Mapped[int] = mapped_column(
        ForeignKey("documents.id", ondelete="CASCADE"), index=True, nullable=False
    )
    section_id: Mapped[int] = mapped_column(
        ForeignKey("sections.id", ondelete="CASCADE"), index=True, nullable=False
    )
    chapter_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    # 教材题的原题号；AI 题为空
    number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    stem: Mapped[str] = mapped_column(MEDIUMTEXT, nullable=False)
    options: Mapped[dict] = mapped_column(JSON, nullable=False)
    answer: Mapped[str] = mapped_column(String(8), nullable=False)
    analysis: Mapped[str] = mapped_column(MEDIUMTEXT, default="", nullable=False)
    # 题干归一化哈希，用于去重
    content_hash: Mapped[str] = mapped_column(String(40), index=True, nullable=False)
    model: Mapped[str | None] = mapped_column(String(64), nullable=True)
    # 手动扩充时记录触发用户；自动补齐为空
    created_by: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=utcnow, onupdate=utcnow, nullable=False
    )


class EmbeddingCache(Base):
    __tablename__ = "embedding_cache"

    content_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    model: Mapped[str] = mapped_column(String(128), primary_key=True)
    dim: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    vector: Mapped[bytes] = mapped_column(VARBINARY(8192), nullable=False)


class Conversation(Base):
    __tablename__ = "conversations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    title: Mapped[str] = mapped_column(String(255), default="新对话", nullable=False)
    chapter_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=utcnow, onupdate=utcnow, nullable=False
    )


class Message(Base):
    __tablename__ = "messages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    conversation_id: Mapped[int] = mapped_column(
        ForeignKey("conversations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    role: Mapped[str] = mapped_column(String(16), nullable=False)
    content: Mapped[str] = mapped_column(MEDIUMTEXT, nullable=False)
    citations: Mapped[list | None] = mapped_column(JSON, nullable=True)
    model: Mapped[str | None] = mapped_column(String(128), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
