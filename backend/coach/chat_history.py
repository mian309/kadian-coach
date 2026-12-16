"""Opt-in history for registered accounts. Independent of model access and grading."""
from datetime import timedelta, timezone
from typing import Annotated, Literal

from fastapi import Depends, HTTPException, Query
from pydantic import Field, model_validator
from sqlalchemy import delete, select, update
from sqlalchemy.exc import IntegrityError

from .assessments import StrictBody
from .storage import ChatShelf, CloudChat, now

PATH = '/api/ai-chat/history'
MAX_CHATS = 30
ChatId = Annotated[str, Field(pattern='^[a-f0-9]{32}$')]
Short = Annotated[str, Field(max_length=800)]
STALE = '另一台设备更新了历史，请同步后重试。'


class Turn(StrictBody):
    question: Short
    answer: str = Field(max_length=2400)
    truncated: bool = False


class Exercise(StrictBody):
    exercise_id: str = Field(min_length=1, max_length=64)


class Paper(StrictBody):
    attempt_id: ChatId
    index: int = Field(ge=0, lt=18)


class Topic(StrictBody):
    key: Literal['snapshot']
    title: Short
    prompt: str = Field(max_length=6000)
    latex: str = Field(max_length=6000)
    parts: list[Annotated[str, Field(max_length=2000)]] = Field(max_length=100)
    steps: list[Annotated[str, Field(max_length=3000)]] = Field(max_length=30)
    ref: Exercise | Paper


class Chat(StrictBody):
    id: ChatId
    mode: Literal['free', 'problem', 'steps']
    draft: Short
    turns: list[Turn] = Field(max_length=20)
    topic: Topic | None = None

    @model_validator(mode='after')
    def check(self):
        if (self.mode == 'free') != (self.topic is None) or not (self.draft.strip() or self.turns):
            raise ValueError('对话内容或类型无效。')
        if self.topic:
            steps = self.topic.steps
            if (steps and self.mode != 'steps') or sum(map(len, steps)) > 3000:
                raise ValueError('请检查已确认的步骤。')
        if len(self.model_dump_json()) > 110000:
            raise ValueError('对话过长。')
        return self


class Change(StrictBody):
    owner: ChatId
    op: Literal['enable', 'disable', 'sync', 'clear']
    revision: int = Field(ge=0, le=2147483646)
    save: list[Chat] = Field(default_factory=list, max_length=MAX_CHATS)
    remove: list[ChatId] = Field(default_factory=list, max_length=MAX_CHATS)

    @model_validator(mode='after')
    def check(self):
        ids = [c.id for c in self.save] + self.remove
        if (self.op == 'sync') != bool(ids) or len(ids) != len(set(ids)):
            raise ValueError('同步操作无效。')
        return self


def _rows(db, owner):
    return db.scalars(select(CloudChat).where(
        CloudChat.owner_id == owner, CloudChat.updated_at > now() - timedelta(days=30)
    ).order_by(CloudChat.updated_at.desc(), CloudChat.id).limit(MAX_CHATS)).all()


def export(db, owner):
    return [dict(**r.content, updated_at=r.updated_at) for r in _rows(db, owner)]


def _state(db, owner, since):
    shelf = db.get(ChatShelf, owner)
    if not shelf:
        return dict(enabled=False, revision=0, epoch=0, entries=[])
    rows = _rows(db, owner) if shelf.enabled else []
    # A second read also detects a concurrent disable/clear on READ COMMITTED.
    if db.scalar(select(ChatShelf.revision).where(ChatShelf.owner_id == owner)) != shelf.revision:
        raise HTTPException(409, STALE)
    return dict(enabled=shelf.enabled, revision=shelf.revision, epoch=shelf.epoch, entries=[
        dict(id=r.id, version=r.version,
             modified=int(r.updated_at.replace(tzinfo=timezone.utc).timestamp()*1000),
             **({'chat': r.content} if r.version > since else {})) for r in rows])


def install(app, current_user, db_session):
    def registered(user=Depends(current_user)):
        if not user.username:
            raise HTTPException(403, '注册后才能同步答疑历史。')
        return user.id

    @app.get(PATH)
    def read(since: int = Query(default=0, ge=0), owner=Depends(registered), db=Depends(db_session)):
        return _state(db, owner, since)

    @app.put(PATH)
    def write(body: Change, owner=Depends(registered), db=Depends(db_session)):
        if body.owner != owner:
            raise HTTPException(403, '账号已切换。')
        revision = body.revision + 1
        # One atomic compare-and-swap covers the entire change. A cleared
        # epoch invalidates even offline drafts missing from the manifest.
        if body.op == 'enable' and not body.revision:
            db.add(ChatShelf(owner_id=owner, revision=1, epoch=1, enabled=True))
            try:
                db.flush()
            except IntegrityError:
                db.rollback()
                raise HTTPException(409, STALE)
        else:
            result = db.execute(update(ChatShelf).where(
                ChatShelf.owner_id == owner, ChatShelf.revision == body.revision,
                ChatShelf.enabled == (body.op != 'enable')
            ).values(revision=revision, enabled=body.op != 'disable',
                     epoch=ChatShelf.epoch + int(body.op != 'sync')))
            if result.rowcount != 1:
                raise HTTPException(409, STALE)
        own = delete(CloudChat).where(CloudChat.owner_id == owner)
        if body.op in ('disable', 'clear'):
            db.execute(own)
        elif body.op == 'sync':
            instant = now()
            db.execute(own.where(CloudChat.updated_at <= instant - timedelta(days=30)))
            db.execute(own.where(CloudChat.id.in_(body.remove + [c.id for c in body.save])))
            # Input is oldest first. Preserve its ordering on a batch import,
            # without relying on the clocks of the sending devices.
            for i, chat in enumerate(body.save):
                db.add(CloudChat(owner_id=owner, id=chat.id, version=revision,
                                 updated_at=instant - timedelta(milliseconds=len(body.save)-i-1),
                                 content=chat.model_dump(exclude_none=True)))
            db.flush()
            keep = [r.id for r in _rows(db, owner)]
            db.execute(own.where(CloudChat.id.not_in(keep)))
        state = _state(db, owner, revision)
        db.commit()
        return state
