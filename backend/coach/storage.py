"""Private per-user records. SQLite for one machine, PostgreSQL for Compose."""
import os
from datetime import datetime, timezone
from uuid import uuid4
from sqlalchemy import create_engine, event, String, Text, DateTime, Integer, Boolean, JSON, ForeignKey, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker
from sqlalchemy.engine import URL


def configured_database_url():
    if os.getenv('DATABASE_URL'):
        return os.environ['DATABASE_URL']
    if not os.getenv('POSTGRES_HOST'):
        return None
    if not os.getenv('POSTGRES_PASSWORD'):
        raise ValueError('POSTGRES_PASSWORD is required when POSTGRES_HOST is set')
    return URL.create('postgresql+psycopg', username=os.getenv('POSTGRES_USER', 'coach'),
                      password=os.environ['POSTGRES_PASSWORD'], host=os.environ['POSTGRES_HOST'],
                      port=int(os.getenv('POSTGRES_PORT', '5432')), database=os.getenv('POSTGRES_DB', 'coach')).render_as_string(hide_password=False)


def now():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def uid():
    return uuid4().hex


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = 'users'
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    name: Mapped[str] = mapped_column(String(60), default='同学')
    username: Mapped[str | None] = mapped_column(String(32), unique=True, nullable=True)
    password_hash: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)


class ChatShelf(Base):
    __tablename__ = 'chat_shelves'
    owner_id: Mapped[str] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'), primary_key=True)
    enabled: Mapped[bool] = mapped_column(Boolean)
    revision: Mapped[int] = mapped_column(Integer)
    epoch: Mapped[int] = mapped_column(Integer)


class CloudChat(Base):
    __tablename__ = 'cloud_chats'
    owner_id: Mapped[str] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'), primary_key=True)
    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    version: Mapped[int] = mapped_column(Integer)
    updated_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    content: Mapped[dict] = mapped_column(JSON)


class Token(Base):
    __tablename__ = 'tokens'
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    owner_id: Mapped[str] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'), index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime, index=True)


class UserAvatar(Base):
    __tablename__ = 'user_avatars'
    owner_id: Mapped[str] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'), primary_key=True)
    path: Mapped[str] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=now)


class Upload(Base):
    __tablename__ = 'uploads'
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    owner_id: Mapped[str] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'), index=True)
    path: Mapped[str] = mapped_column(Text)
    width: Mapped[int] = mapped_column(Integer)
    height: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now, index=True)


class LearningSession(Base):
    __tablename__ = 'learning_sessions'
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    owner_id: Mapped[str] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'), index=True)
    exercise_id: Mapped[str] = mapped_column(String(40))
    upload_id: Mapped[str | None] = mapped_column(ForeignKey('uploads.id', ondelete='SET NULL'), nullable=True, index=True)
    input_mode: Mapped[str] = mapped_column(String(16), default='text')
    steps: Mapped[list] = mapped_column(JSON)
    diagnosis: Mapped[dict] = mapped_column(JSON)
    revisions: Mapped[list] = mapped_column(JSON, default=list)
    hints: Mapped[list] = mapped_column(JSON, default=list)
    events: Mapped[list] = mapped_column(JSON, default=list)
    appeals: Mapped[list] = mapped_column(JSON, default=list)
    max_hint: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now, index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=now)


class Variant(Base):
    __tablename__ = 'variants'
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    owner_id: Mapped[str] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'), index=True)
    session_id: Mapped[str | None] = mapped_column(ForeignKey('learning_sessions.id', ondelete='CASCADE'), index=True, nullable=True)
    # One initial test and one scheduled retest per learning session, including concurrent requests.
    key: Mapped[str] = mapped_column(String(80), unique=True)
    payload: Mapped[dict] = mapped_column(JSON)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    first_correct: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    completed: Mapped[bool] = mapped_column(Boolean, default=False)
    is_retest: Mapped[bool] = mapped_column(Boolean, default=False)
    submissions: Mapped[list] = mapped_column(JSON, default=list)
    due_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now, index=True)


class Job(Base):
    __tablename__ = 'jobs'
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    owner_id: Mapped[str] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'), index=True)
    upload_id: Mapped[str] = mapped_column(ForeignKey('uploads.id', ondelete='CASCADE'), index=True)
    status: Mapped[str] = mapped_column(String(16), default='queued')
    mode: Mapped[str] = mapped_column(String(16), default='text')
    crop: Mapped[list | None] = mapped_column(JSON, nullable=True)
    result: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now, index=True)


class VisualProgress(Base):
    __tablename__ = 'visual_progress'
    owner_id: Mapped[str] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'), primary_key=True)
    question_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    first_choice: Mapped[int] = mapped_column(Integer)
    latest_choice: Mapped[int] = mapped_column(Integer)
    attempts: Mapped[int] = mapped_column(Integer)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=now, index=True)


class WorkshopProgress(Base):
    __tablename__ = 'workshop_progress'
    __table_args__ = (UniqueConstraint('owner_id', 'task_id', 'mode'),)
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    owner_id: Mapped[str] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'))
    task_id: Mapped[str] = mapped_column(String(24))
    mode: Mapped[str] = mapped_column(String(16))
    version: Mapped[int] = mapped_column(Integer, default=1)
    history: Mapped[list] = mapped_column(JSON, default=list)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    errors: Mapped[dict] = mapped_column(JSON, default=dict)
    hints_used: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=now, index=True)


class ReviewQuota(Base):
    """Daily counters only. Never persist prompts or model answers."""
    __tablename__ = 'review_quotas'
    bucket: Mapped[str] = mapped_column(String(50), primary_key=True)
    owner_id: Mapped[str | None] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'), nullable=True)
    used: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now, index=True)


class AssessmentAttempt(Base):
    """Standalone free-response papers and drills. An active slot survives reconnects."""
    __tablename__ = 'assessment_attempts'
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    owner_id: Mapped[str] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'), index=True)
    active_key: Mapped[str | None] = mapped_column(String(110), unique=True, nullable=True)
    pack_id: Mapped[str] = mapped_column(String(48))
    version: Mapped[int] = mapped_column(Integer, default=1)
    snapshot: Mapped[dict] = mapped_column(JSON)
    summary: Mapped[dict] = mapped_column(JSON)
    answers: Mapped[dict] = mapped_column(JSON, default=dict)
    position: Mapped[int] = mapped_column(Integer, default=0)
    flags: Mapped[list] = mapped_column(JSON, default=list)
    report: Mapped[dict | None] = mapped_column(JSON(none_as_null=True), nullable=True)
    self_checks: Mapped[list | None] = mapped_column(JSON(none_as_null=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=now, index=True)


class ExamAttempt(Base):
    __tablename__ = 'exam_attempts'
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    owner_id: Mapped[str] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'), index=True)
    # A nullable unique slot guarantees one resumable draft, even on simultaneous requests.
    active_key: Mapped[str | None] = mapped_column(String(32), unique=True, nullable=True)
    form: Mapped[str] = mapped_column(String(1))
    version: Mapped[int] = mapped_column(Integer, default=1)
    answers: Mapped[dict] = mapped_column(JSON, default=dict)
    report: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=now, index=True)


class ExamPaper(Base):
    """Immutable question snapshot for scoped papers; v1.8 attempts have no row."""
    __tablename__ = 'exam_papers'
    attempt_id: Mapped[str] = mapped_column(ForeignKey('exam_attempts.id', ondelete='CASCADE'), primary_key=True)
    questions: Mapped[list] = mapped_column(JSON)


class StudyPlan(Base):
    __tablename__ = 'study_plans'
    owner_id: Mapped[str] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'), primary_key=True)
    version: Mapped[int] = mapped_column(Integer, default=1)
    exam_date: Mapped[str] = mapped_column(String(10))
    daily_minutes: Mapped[int] = mapped_column(Integer)
    scope: Mapped[list] = mapped_column(JSON)
    tasks: Mapped[list] = mapped_column(JSON, default=list)
    acknowledgements: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=now, index=True)


class Document(Base):
    __tablename__ = 'documents'
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    owner_id: Mapped[str] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'), index=True)
    name: Mapped[str] = mapped_column(String(180))
    path: Mapped[str] = mapped_column(Text)
    pages: Mapped[list] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now, index=True)


def database(data_dir, url=None):
    url = url or f'sqlite:///{(data_dir / "coach.db").as_posix()}'
    engine = create_engine(url, connect_args={'check_same_thread': False, 'timeout': 30} if url.startswith('sqlite') else {}, pool_pre_ping=True)
    if url.startswith('sqlite'):
        @event.listens_for(engine, 'connect')
        def configure(dbapi, _):
            dbapi.execute('PRAGMA foreign_keys=ON')
            dbapi.execute('PRAGMA journal_mode=WAL')
    Base.metadata.create_all(engine)
    return engine, sessionmaker(engine, expire_on_commit=False)
