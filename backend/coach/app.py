import asyncio
import hashlib
import hmac
import io
import json
import logging
import os
import re
import secrets
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from datetime import timedelta
from pathlib import Path
from threading import Lock
from time import monotonic
from typing import Literal

from fastapi import FastAPI, Depends, HTTPException, UploadFile, File, Header, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from PIL import Image, UnidentifiedImageError
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select, delete, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import defer

from . import __version__
from .curriculum import KNOWLEDGE, get_exercise, list_exercises
from .engine import get_hints, generate_variant, check_answer
from .lessons import LESSONS
from .knowledge_guides import GUIDES
from .extensions import public_extension
from .elimination import TASKS, CHALLENGES, EliminationBody, evaluate as evaluate_elimination
from .workshop_progress import Mode, ProgressCommand, find_progress, snapshot, execute as execute_progress
from . import assessments, chat_history, cloud_review, exam, process_coach
from .storage import AssessmentAttempt, ReviewQuota
from .practice_selection import can_answer_variant, can_revise_session, last_submission_at
from .request_budget import Busy, RequestBudget
from .remediation_content import MISCONCEPTIONS, SYNTHESIS_CASES
from .course_catalog import CHAPTERS, TOPICS
from .course_content import COURSE_LESSONS
from .providers import assess, provider_status, run_ocr_job
from .image_utils import image_work_lock, opaque_image
from .storage import database, now, uid, User, Token, Upload, LearningSession, Variant, Job, Document, WorkshopProgress, StudyPlan, ExamAttempt, VisualProgress, UserAvatar
from . import visual_study

ROOT = Path(__file__).resolve().parents[2]
Image.MAX_IMAGE_PIXELS = 16_000_000
PROVIDER_STATUS_TTL = 10.0
SECURITY_HEADERS = {
    'X-Content-Type-Options': 'nosniff',
    'Referrer-Policy': 'same-origin',
    'X-Frame-Options': 'DENY',
    'Content-Security-Policy': "frame-ancestors 'none'; base-uri 'self'; object-src 'none'",
    'Permissions-Policy': 'camera=(), microphone=(), geolocation=()',
}


def configured_cors_origins():
    # Origins are scheme://host[:port] in browsers. Ignore formatting added by
    # shell files and reverse-proxy templates instead of silently rejecting a
    # legitimate deployment origin.
    return [
        origin.strip().rstrip('/')
        for origin in (os.getenv('CORS_ORIGINS') or '').split(',')
        if origin.strip()
    ]


async def periodic_maintenance(task, interval=3600):
    while True:
        try:
            await task()
        except Exception as exc:
            # Keep the schedule alive after a failure (for example, a file
            # locked by another program). Log only the fixed exception type.
            logging.getLogger(__name__).warning('Periodic maintenance failed: %s', type(exc).__name__)
        await asyncio.sleep(interval)


def stamp(value, *, timespec='seconds'):
    return value.isoformat(timespec=timespec) + 'Z' if value else None


def password_hash(password, salt=None):
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac('sha256', password.encode(), salt.encode(), 400_000).hex()
    return salt + ':' + digest


class GuestBody(BaseModel):
    name: str = Field(default='同学', min_length=1, max_length=30)


class LoginBody(BaseModel):
    username: str = Field(min_length=3, max_length=32, pattern=r'^[a-zA-Z0-9_-]+$')
    password: str = Field(min_length=8, max_length=128)


class RegisterBody(LoginBody):
    name: str = Field(default='同学', min_length=1, max_length=30)


class StepsBody(BaseModel):
    steps: list[str] = Field(min_length=1, max_length=30)

    @field_validator('steps')
    @classmethod
    def validate_steps(cls, value):
        if any(not s.strip() or len(s) > 800 for s in value):
            raise ValueError('每一步需填写 1–800 个字符')
        return [s.strip() for s in value]


class SessionBody(StepsBody):
    exercise_id: str
    upload_id: str | None = None
    ocr_confirmed: bool = False
    input_mode: Literal['text', 'photo', 'handwriting', 'sample'] = 'text'


class RevisionBody(StepsBody):
    expected_revision: int = Field(ge=0)


class DeleteAccountBody(BaseModel):
    account_id: str = Field(min_length=32, max_length=32)


class CoachBody(BaseModel):
    revision: int = Field(ge=0)
    version: int = Field(ge=0)
    reply: str | None = Field(default=None, min_length=1, max_length=80)
    feedback: Literal['agree', 'arithmetic', 'recognition', 'method', 'unsure'] | None = None


class HintBody(BaseModel):
    expected_revision: int | None = Field(default=None, ge=0)
    level: int = Field(ge=1, le=3)


class AnswerBody(BaseModel):
    answer: str = Field(min_length=1, max_length=800)


class OCRBody(BaseModel):
    mode: Literal['text', 'formula'] = 'text'
    crop: list[float] | None = None

    @field_validator('crop')
    @classmethod
    def valid_crop(cls, value):
        if value is not None and (len(value) != 4 or not all(0 <= x <= 1 for x in value) or value[2]-value[0] < .02 or value[3]-value[1] < .02):
            raise ValueError('请选取有效的图片区域')
        return value


class EventBody(BaseModel):
    kind: Literal['think_started', 'think_finished', 'source_opened']


class AppealBody(BaseModel):
    reason: str = Field(min_length=5, max_length=1000)


def user_json(user, db=None):
    avatar = db.get(UserAvatar, user.id) if db is not None else None
    has_avatar = bool(avatar and avatar.path and Path(avatar.path).is_file())
    return {'id': user.id, 'name': user.name, 'username': user.username, 'guest': not bool(user.username),
            'has_avatar': has_avatar,
            'avatar_version': stamp(avatar.updated_at, timespec='microseconds') if has_avatar else None}


def session_json(row, full=True):
    data = {'id': row.id, 'exercise_id': row.exercise_id, 'title': get_exercise(row.exercise_id)['title'], 'input_mode': row.input_mode, 'upload_id': row.upload_id, 'diagnosis': row.diagnosis, 'max_hint': row.max_hint, 'created_at': stamp(row.created_at), 'updated_at': stamp(row.updated_at), 'revision_count': len(row.revisions)}
    data['last_submitted_at'] = stamp(last_submission_at(row), timespec='microseconds')
    data['total_hints'] = process_coach.hint_count(row)
    if full:
        data.update(steps=row.steps, hints=row.hints, events=row.events, appeals=row.appeals, revisions=row.revisions)
    return data


def variant_json(row):
    from .answer_grid import grid_shape
    public = {k: v for k, v in row.payload.items() if k != 'answer'}
    if shape := grid_shape(public.get('exercise_id')):
        public['grid_shape'] = shape
    return {**public, 'id': row.id, 'session_id': row.session_id, 'attempts': row.attempts, 'completed': row.completed, 'first_correct': row.first_correct, 'is_retest': row.is_retest, 'due_at': stamp(row.due_at), 'created_at': stamp(row.created_at)}


def create_app(data_dir=None, testing=False):
    data_dir = Path(data_dir or os.getenv('DATA_DIR', ROOT / 'data')).resolve()
    files_dir = data_dir / 'private'
    files_dir.mkdir(parents=True, exist_ok=True)
    from .storage import configured_database_url
    database_url = None if testing else configured_database_url()
    engine, factory = database(data_dir, database_url)
    pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix='local-ocr')
    limits = RequestBudget()
    providers_lock = Lock()
    providers_cache = {'value': None, 'expires': 0.0}

    def providers_snapshot():
        with providers_lock:
            current = monotonic()
            if providers_cache['value'] is None or current >= providers_cache['expires']:
                providers_cache['value'] = provider_status()
                providers_cache['expires'] = current + PROVIDER_STATUS_TTL
            return providers_cache['value']

    def cleanup():
        cutoff = now() - timedelta(days=30)
        with factory() as db:
            for model in (LearningSession, Variant, Job, Upload, Document):
                for row in db.scalars(select(model).where(model.created_at < cutoff)).all():
                    if hasattr(row, 'path'):
                        try:
                            Path(row.path).unlink(missing_ok=True)
                        except OSError as exc:
                            # A locked file must not abort retention for every
                            # other account. Keep this row for the next run.
                            logging.getLogger(__name__).warning(
                                'Cleanup kept %s %s because its file could not be removed: %s',
                                model.__name__, row.id, type(exc).__name__)
                            continue
                    db.delete(row)
                db.flush()
            db.execute(delete(chat_history.CloudChat).where(chat_history.CloudChat.updated_at <= cutoff))
            db.execute(delete(VisualProgress).where(VisualProgress.updated_at < cutoff))
            db.execute(delete(WorkshopProgress).where(WorkshopProgress.updated_at < cutoff))
            db.execute(delete(StudyPlan).where(StudyPlan.updated_at < cutoff))
            db.execute(delete(ExamAttempt).where(ExamAttempt.updated_at < cutoff))
            db.execute(delete(AssessmentAttempt).where(AssessmentAttempt.updated_at < cutoff))
            db.execute(delete(ReviewQuota).where(ReviewQuota.created_at < now()-timedelta(days=2)))
            db.execute(delete(Token).where(Token.expires_at < now()))
            db.commit()

    @asynccontextmanager
    async def lifespan(app):
        if testing or not os.getenv('REDIS_URL'):
            # A new single-process server has no surviving local OCR threads.
            with factory() as db:
                db.execute(update(Job).where(Job.status.in_(['queued', 'running'])).values(
                    status='failed', error='本地服务已重新启动，上次识别已中断。可以重新提交。'))
                db.commit()
        task = asyncio.create_task(periodic_maintenance(lambda: asyncio.to_thread(cleanup)))
        yield
        task.cancel()
        try: await task
        except asyncio.CancelledError: pass
        pool.shutdown(wait=False, cancel_futures=True)
        engine.dispose()

    app = FastAPI(title='卡点教练', version=__version__, lifespan=lifespan)
    app.state.db = factory
    app.state.cleanup = cleanup

    @app.middleware('http')
    async def headers_and_limits(request: Request, call_next):
        response = None
        if request.url.path.startswith('/api/') and request.method != 'OPTIONS' and not testing:
            ip = request.client.host if request.client else 'local'
            try:
                request.state.reservation = limits.begin(ip, request.url.path)
            except Busy as busy:
                response = JSONResponse({'detail': busy.detail}, 429, headers=busy.headers)
        if response is None:
            response = await call_next(request)
        for name, value in SECURITY_HEADERS.items():
            response.headers[name] = value
        if request.url.path.startswith('/api/'):
            response.headers['Cache-Control'] = 'no-store'
        elif request.url.path in ('/', '/index.html'):
            # Revalidate the entry point so it references the current hashed chunks.
            response.headers['Cache-Control'] = 'no-cache'
        return response

    # Apply CORS to early rate-limit responses too, including on Android.
    app.add_middleware(CORSMiddleware, allow_origins=[
        'http://localhost:5173', 'http://127.0.0.1:5173', 'http://localhost:8765', 'http://127.0.0.1:8765',
        'https://appassets.androidplatform.net', *configured_cors_origins()
    ], allow_methods=['GET', 'POST', 'PUT', 'DELETE'], allow_headers=['Authorization', 'Content-Type'],
        expose_headers=['Retry-After'])

    def db_session():
        with factory() as db: yield db

    def current_user(request: Request, authorization: str | None = Header(default=None), db=Depends(db_session)):
        if not authorization or not authorization.startswith('Bearer '): raise HTTPException(401, '请重新进入学习空间。')
        token = db.get(Token, hashlib.sha256(authorization[7:].encode()).hexdigest())
        if not token or token.expires_at < now(): raise HTTPException(401, '登录已过期，请重新登录。')
        user = db.get(User, token.owner_id)
        if not user: raise HTTPException(401, '账号不存在。')
        try:
            limits.verified(getattr(request.state, 'reservation', None), user.id, request.method)
        except Busy as busy:
            raise HTTPException(429, busy.detail, headers=busy.headers) from busy
        return user

    def owned(db, model, record_id, owner):
        row = db.scalar(select(model).where(model.id == record_id, model.owner_id == owner.id))
        if not row: raise HTTPException(404, '记录不存在或已删除。')
        return row

    def issue_token(db, user):
        raw = secrets.token_urlsafe(36)
        db.add(Token(id=hashlib.sha256(raw.encode()).hexdigest(), owner_id=user.id, expires_at=now()+timedelta(days=30)))
        db.commit()
        return {'token': raw, 'user': user_json(user, db)}

    def exercise_or_404(exercise_id):
        try: return get_exercise(exercise_id)
        except ValueError: raise HTTPException(404, '当前章节没有这道题。')

    def citation(db, user, concept):
        card = KNOWLEDGE[concept]
        matches = []
        for document in db.scalars(select(Document).where(Document.owner_id == user.id)):
            for page in document.pages:
                score = sum(page['text'].count(word) for word in card['keywords'])
                if score:
                    matches.append((score, document, page))
        result = {'id': concept, 'title': card['title'], 'source': card['source'], 'section': card['section'], 'text': card['body'], 'type': 'card'}
        if matches:
            _, document, page = max(matches, key=lambda item: item[0])
            # The quoted excerpt is verbatim text from the user's actual PDF page.
            start = next((max(0, page['text'].find(w)-60) for w in card['keywords'] if w in page['text']), 0)
            result['document'] = {'id': document.id, 'name': document.name, 'page': page['page'], 'excerpt': page['text'][start:start+450], 'note': '按关键词检索的相关资料，需结合原文判断适用条件。'}
        return result

    @app.get('/api/health')
    def health():
        return {'ok': True, 'chapter': '线性代数六章核心内容', 'version': app.version, 'providers': providers_snapshot(), 'retention_days': 30, 'queue': 'redis' if os.getenv('REDIS_URL') and not testing else 'local', 'storage': 'postgresql' if database_url else 'sqlite'}

    @app.post('/api/auth/guest')
    def guest(body: GuestBody, db=Depends(db_session)):
        user = User(name=body.name.strip() or '同学')
        db.add(user)
        db.flush()
        return issue_token(db, user)

    @app.post('/api/auth/register')
    def register(body: RegisterBody, user=Depends(current_user), db=Depends(db_session)):
        if user.username: raise HTTPException(409, '当前账号已经注册。')
        if db.scalar(select(User).where(User.username == body.username.lower())): raise HTTPException(409, '这个用户名已经有人使用。')
        user.username, user.password_hash, user.name = body.username.lower(), password_hash(body.password), body.name
        try: db.commit()
        except IntegrityError:
            db.rollback()
            raise HTTPException(409, '这个用户名已经有人使用。')
        return user_json(user, db)

    @app.post('/api/auth/login')
    def login(body: LoginBody, db=Depends(db_session)):
        user = db.scalar(select(User).where(User.username == body.username.lower()))
        stored = user.password_hash if user and user.password_hash else password_hash('invalid-password', '0'*32)
        candidate = password_hash(body.password, stored.split(':')[0])
        if not user or not hmac.compare_digest(candidate, stored): raise HTTPException(401, '用户名或密码不正确。')
        return issue_token(db, user)

    @app.post('/api/auth/logout')
    def logout(authorization: str = Header(), user=Depends(current_user), db=Depends(db_session)):
        db.execute(delete(Token).where(Token.id == hashlib.sha256(authorization[7:].encode()).hexdigest()))
        db.commit()
        return {'ok': True}

    @app.get('/api/me')
    def me(user=Depends(current_user), db=Depends(db_session)): return user_json(user, db)

    @app.get('/api/me/avatar')
    def avatar(user=Depends(current_user), db=Depends(db_session)):
        row = db.get(UserAvatar, user.id)
        if not row or not Path(row.path).is_file():
            raise HTTPException(404, '还没有设置头像。')
        return FileResponse(row.path, media_type='image/jpeg')

    @app.post('/api/me/avatar')
    def upload_avatar(file: UploadFile = File(), user=Depends(current_user), db=Depends(db_session)):
        if file.file.seek(0, os.SEEK_END) > 5 * 1024 * 1024:
            raise HTTPException(413, '头像图片不能超过 5 MB。')
        file.file.seek(0)
        avatar_dir = files_dir / 'avatars'
        avatar_dir.mkdir(parents=True, exist_ok=True)
        path = avatar_dir / f'{user.id}.jpg'
        temporary = avatar_dir / f'{uid()}.tmp'
        db.commit()
        with image_work_lock:
            image = None
            square = None
            try:
                with Image.open(file.file) as original:
                    if (original.format not in {'JPEG','PNG','WEBP'} or
                            original.width * original.height > 16_000_000 or min(original.size) < 30):
                        raise ValueError('size')
                    image = opaque_image(original)
                    side = min(image.size)
                    left = (image.width - side) // 2
                    top = (image.height - side) // 2
                    # Resize directly from the square region, without allocating another full-size crop.
                    square = image.resize((256, 256), Image.Resampling.LANCZOS,
                                          box=(left,top,left+side,top+side))
                square.info.clear()
                square.save(temporary, 'JPEG', quality=88, optimize=True)
                temporary.replace(path)
            except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError):
                raise HTTPException(422, '请上传有效的 PNG、JPEG 或 WebP 图片，短边至少 30 像素，最多 1600 万像素。')
            finally:
                temporary.unlink(missing_ok=True)
                if square is not None:
                    square.close()
                if image is not None:
                    image.close()
        row = db.get(UserAvatar, user.id)
        timestamp = now()
        if row:
            row.path = str(path)
            row.updated_at = timestamp
        else:
            db.add(UserAvatar(owner_id=user.id, path=str(path), updated_at=timestamp))
        db.commit()
        return user_json(user, db)

    @app.delete('/api/me/avatar')
    def remove_avatar(user=Depends(current_user), db=Depends(db_session)):
        row = db.get(UserAvatar, user.id)
        if row:
            Path(row.path).unlink(missing_ok=True)
            db.delete(row)
            db.commit()
        return user_json(user, db)

    @app.get('/api/exercises')
    def exercises(): return list_exercises()

    @app.get('/api/elimination/tasks')
    def elimination_tasks(mode: Mode = 'guided', user=Depends(current_user)):
        return [{'id': key, **value} for key, value in (TASKS if mode == 'guided' else CHALLENGES).items()]

    @app.get('/api/elimination/progress')
    def progress_list(mode: Mode = 'guided', user=Depends(current_user), db=Depends(db_session)):
        return [snapshot(row, row.task_id, row.mode) for row in db.scalars(select(WorkshopProgress).where(
            WorkshopProgress.owner_id == user.id, WorkshopProgress.mode == mode))]

    @app.get('/api/elimination/progress/{task_id}')
    def progress_get(task_id: str, mode: Mode = 'guided', user=Depends(current_user), db=Depends(db_session)):
        return snapshot(find_progress(db, user.id, task_id, mode), task_id, mode)

    @app.post('/api/elimination/progress')
    def progress_command(body: ProgressCommand, user=Depends(current_user), db=Depends(db_session)):
        return execute_progress(db, user.id, body)

    @app.post('/api/elimination')
    def elimination(body: EliminationBody, user=Depends(current_user)):
        try:
            return evaluate_elimination(body.task_id, [op.model_dump() for op in body.history],
                                        body.operation.model_dump() if body.operation else None,
                                        body.row_result, body.demonstrate)
        except ValueError as error:
            raise HTTPException(400, str(error)) from error

    @app.get('/api/visual-study')
    def visual_questions(user=Depends(current_user), db=Depends(db_session)):
        return visual_study.catalog(visual_study.records(db, user.id))

    @app.post('/api/visual-study/{question_id}')
    def visual_answer(question_id: str, body: visual_study.Answer, user=Depends(current_user), db=Depends(db_session)):
        return visual_study.submit(db, user.id, question_id, body)

    assessments.install(app, current_user, db_session)
    cloud_review.install(app, current_user, db_session)
    chat_history.install(app, current_user, db_session)

    @app.get('/api/exam')
    def exam_dashboard(user=Depends(current_user), db=Depends(db_session)):
        return exam.dashboard(db, user.id)

    @app.post('/api/exam/attempts')
    def exam_begin(body: exam.BeginCommand | None = None, user=Depends(current_user), db=Depends(db_session)):
        return exam.begin_attempt(db, user.id, body)

    @app.put('/api/exam/attempts/{attempt_id}')
    def exam_save(attempt_id: str, body: exam.AnswerCommand, user=Depends(current_user), db=Depends(db_session)):
        return exam.save_attempt(db, user.id, attempt_id, body)

    @app.delete('/api/exam/attempts/{attempt_id}')
    def exam_cancel(attempt_id: str, body: exam.CancelCommand, user=Depends(current_user), db=Depends(db_session)):
        return exam.cancel_attempt(db, user.id, attempt_id, body)

    @app.post('/api/exam/sprint')
    def exam_sprint(body: exam.PlanCommand, user=Depends(current_user), db=Depends(db_session)):
        return exam.preview_sprint(db, user.id, body)

    @app.put('/api/exam/plan/adjustment')
    def exam_adjustment(body: exam.Adjustment, user=Depends(current_user), db=Depends(db_session)):
        return exam.set_adjustment(db, user.id, body)

    @app.post('/api/exam/plan')
    def exam_plan(body: exam.PlanCommand, user=Depends(current_user), db=Depends(db_session)):
        return exam.save_plan(db, user.id, body)

    @app.post('/api/exam/acknowledge')
    def exam_acknowledge(body: exam.Acknowledge, user=Depends(current_user), db=Depends(db_session)):
        return exam.acknowledge(db, user.id, body)

    @app.get('/api/course')
    def course_catalog():
        return {'chapters': CHAPTERS, 'topics': TOPICS, 'exercise_count': len(list_exercises()), 'diagnostic_question_count': 68,
                'misconceptions': MISCONCEPTIONS, 'synthesis_cases': SYNTHESIS_CASES}

    @app.get('/api/knowledge')
    def knowledge():
        result = []
        for key, value in KNOWLEDGE.items():
            value = {**value, 'misconception': MISCONCEPTIONS[key],
                     'synthesis_ids': [case['id'] for case in SYNTHESIS_CASES if key in case['concept_ids']]}
            if key in COURSE_LESSONS:
                result.append({'id': key, **value, 'course': COURSE_LESSONS[key]})
                continue
            guide = GUIDES[key]
            public_example = {k: v for k, v in guide['counterexample'].items() if k not in {'matrices', 'checks'}}
            result.append({'id': key, **value, 'lesson': LESSONS[key], 'guide': {**guide, 'counterexample': public_example}, 'extension': public_extension(key)})
        return result

    @app.post('/api/uploads')
    def upload(file: UploadFile = File(), user=Depends(current_user), db=Depends(db_session)):
        # FastAPI runs sync handlers off the event loop. Use its seekable spool
        # directly, including when a large upload has already rolled to disk.
        if file.file.seek(0, os.SEEK_END) > 10*1024*1024:
            raise HTTPException(413, '图片不能超过 10 MB。')
        file.file.seek(0)
        upload_id = uid()
        path = files_dir / f'{upload_id}.png'
        # Release the read transaction while waiting for a local OCR job.
        # The session uses expire_on_commit=False and remains usable below.
        db.commit()
        with image_work_lock:
            try:
                with Image.open(file.file) as original:
                    if original.width*original.height > 16_000_000 or min(original.size) < 30: raise ValueError('size')
                    image = opaque_image(original)
            except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError):
                raise HTTPException(422, '请上传有效的 PNG、JPEG 或 WebP 图片，最多 1600 万像素。')
            if original is not image:
                original.close()
            width, height = image.size
            try:
                image.save(path, 'PNG')
            finally:
                image.close()
        row = Upload(id=upload_id, owner_id=user.id, path=str(path), width=width, height=height)
        db.add(row)
        db.commit()
        return {'id': row.id, 'width': row.width, 'height': row.height}

    @app.get('/api/uploads/{upload_id}/image')
    def image(upload_id: str, user=Depends(current_user), db=Depends(db_session)):
        return FileResponse(owned(db, Upload, upload_id, user).path, media_type='image/png')

    @app.post('/api/uploads/{upload_id}/recognize')
    def ocr(upload_id: str, body: OCRBody, user=Depends(current_user), db=Depends(db_session)):
        owned(db, Upload, upload_id, user)
        db.execute(update(Job).where(Job.owner_id == user.id, Job.status.in_(['queued', 'running']),
                                    Job.created_at < now()-timedelta(minutes=3)).values(
            status='failed', error='上一次识别已超时，可以重新提交或手动录入。'))
        db.commit()
        existing = db.scalar(select(Job).where(Job.owner_id == user.id, Job.status.in_(['queued', 'running'])))
        if existing: raise HTTPException(409, '请等待当前识别任务完成。')
        job = Job(owner_id=user.id, upload_id=upload_id, mode=body.mode, crop=body.crop)
        db.add(job)
        db.commit()
        redis_url = os.getenv('REDIS_URL') if not testing else None
        if redis_url:
            try:
                from redis import Redis
                from rq import Queue
                Queue('ocr', connection=Redis.from_url(redis_url)).enqueue(run_ocr_job, job.id, str(data_dir), database_url, job_timeout=180)
            except Exception:
                job.status, job.error = 'failed', '识别队列暂不可用，请检查 Redis 与 worker。'
                db.commit()
        elif not testing:
            pool.submit(run_ocr_job, job.id, str(data_dir), database_url)
        return {'id': job.id, 'status': job.status}

    @app.get('/api/jobs/{job_id}')
    def job_status(job_id: str, user=Depends(current_user), db=Depends(db_session)):
        job = owned(db, Job, job_id, user)
        if job.status in ('queued', 'running') and now()-job.created_at > timedelta(minutes=3):
            job.status, job.error = 'failed', '识别任务超时，可重新提交或手动录入。'
            db.commit()
        return {'id': job.id, 'status': job.status, 'result': job.result, 'error': job.error}

    @app.post('/api/sessions')
    def create_session(body: SessionBody, user=Depends(current_user), db=Depends(db_session)):
        exercise = exercise_or_404(body.exercise_id)
        if body.upload_id:
            owned(db, Upload, body.upload_id, user)
            if not body.ocr_confirmed: raise HTTPException(409, '请先对照原稿确认识别结果。')
        diagnosis = process_coach.explain(exercise, assess(exercise, body.steps, testing))
        session = LearningSession(owner_id=user.id, exercise_id=body.exercise_id, upload_id=body.upload_id, steps=body.steps, diagnosis=diagnosis, input_mode=body.input_mode,
                                  events=[{'kind': 'verified', 'at': stamp(now(), timespec='microseconds')}] if diagnosis['status'] == 'verified' else [])
        db.add(session)
        db.commit()
        return session_json(session)

    history_limit = 200

    def history_rows(db, owner, *, with_progress=False):
        model = LearningSession
        query = (select(model).where(model.owner_id == owner)
                 .options(defer(model.steps), defer(model.appeals))
                 .order_by(model.updated_at.desc(), model.id.desc()))
        if with_progress:
            # Progress covers every independent exercise. Only load teaching
            # examples that could appear in the first page of history.
            recent = (select(model.id).where(model.owner_id == owner)
                      .order_by(model.updated_at.desc(), model.id.desc()).limit(history_limit))
            query = query.where((model.input_mode != 'sample') | model.id.in_(recent))
        else:
            query = query.limit(history_limit)
        return db.scalars(query)

    @app.get('/api/sessions')
    def sessions(user=Depends(current_user), db=Depends(db_session)):
        return [session_json(row, False) for row in history_rows(db, user.id)]

    @app.get('/api/sessions/{session_id}')
    def session(session_id: str, user=Depends(current_user), db=Depends(db_session)):
        return session_json(owned(db, LearningSession, session_id, user))

    @app.post('/api/sessions/{session_id}/revise')
    def revise(session_id: str, body: RevisionBody, user=Depends(current_user), db=Depends(db_session)):
        row = owned(db, LearningSession, session_id, user)
        if body.expected_revision != len(row.revisions):
            raise HTTPException(409, '这份练习已在其他窗口更新，请从学习记录重新打开后再修改。')
        if not can_revise_session(row): raise HTTPException(409, '本次练习已达到修订上限，请新建练习。')
        exercise = get_exercise(row.exercise_id)
        diagnosis = process_coach.explain(exercise, assess(exercise, body.steps, testing))
        revised_at = now()
        changed = db.execute(update(LearningSession).where(
            LearningSession.id == row.id, LearningSession.owner_id == user.id,
            LearningSession.updated_at == row.updated_at
        ).values(revisions=[*row.revisions, {'steps': row.steps, 'diagnosis': row.diagnosis, 'at': stamp(row.updated_at), 'hints': row.hints,
                                             'revised_at': stamp(revised_at, timespec='microseconds')}],
                 steps=body.steps, diagnosis=diagnosis, updated_at=revised_at, hints=[], max_hint=0,
                 events=[*row.events, {'kind': 'verified', 'at': stamp(revised_at, timespec='microseconds')}] if diagnosis['status'] == 'verified' else row.events
        ).execution_options(synchronize_session=False))
        if changed.rowcount != 1:
            db.rollback()
            raise HTTPException(409, '这份练习刚刚被更新，请从学习记录重新打开后再修改。')
        db.commit()
        db.refresh(row)
        return session_json(row)

    def update_work(db, row, **values):
        result = db.execute(update(LearningSession).where(
            LearningSession.id == row.id, LearningSession.owner_id == row.owner_id,
            LearningSession.updated_at == row.updated_at
        ).values(**values, updated_at=now()).execution_options(synchronize_session=False))
        if result.rowcount != 1:
            db.rollback()
            raise HTTPException(409, '作答已变动，请重新打开这份练习。')
        db.commit()
        db.refresh(row)

    @app.post('/api/sessions/{session_id}/coach')
    def coach_feedback(session_id: str, body: CoachBody, user=Depends(current_user), db=Depends(db_session)):
        row = owned(db, LearningSession, session_id, user)
        coach = row.diagnosis.get('coach')
        if not coach or body.revision != len(row.revisions) or body.version != coach['version']:
            raise HTTPException(409, '作答或追问已更新，请从学习记录重新打开。')
        if (body.feedback is None) == (body.reply is None):
            raise HTTPException(422, '一次只提交一条反馈或一个追问答案。')
        try:
            current = process_coach.next_coach(get_exercise(row.exercise_id), coach, body.feedback, body.reply)
        except RuntimeError as exc:
            raise HTTPException(409, str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(422, '请填写一个数或简单算式，不用写等号。') from exc
        update_work(db, row, diagnosis={**row.diagnosis, 'coach': current})
        return session_json(row)

    @app.post('/api/sessions/{session_id}/hints')
    def hint(session_id: str, body: HintBody, user=Depends(current_user), db=Depends(db_session)):
        row = owned(db, LearningSession, session_id, user)
        if body.expected_revision is not None and body.expected_revision != len(row.revisions):
            raise HTTPException(409, '作答已更新，请重新打开练习再看提示。')
        if body.level > row.max_hint+1: raise HTTPException(409, '请先尝试上一层提示，再继续。')
        previous = next((h for h in row.hints if h['level'] == body.level), None)
        if previous: return previous
        concept = row.diagnosis['concept_id']
        fallback = get_hints(concept, get_exercise(row.exercise_id))[body.level-1]
        text = process_coach.contextual_hint(row.diagnosis.get('coach', {}), body.level, fallback, row.revisions)
        item = {'level': body.level, 'text': text, 'citation': citation(db, user, concept), 'at': stamp(now())}
        update_work(db, row, hints=[*row.hints, item], max_hint=body.level)
        return item

    @app.post('/api/sessions/{session_id}/events')
    def log_event(session_id: str, body: EventBody, user=Depends(current_user), db=Depends(db_session)):
        row = owned(db, LearningSession, session_id, user)
        events = row.events
        if len(events) >= 500: raise HTTPException(409, '记录数量已达上限。')
        if body.kind == 'think_finished':
            last = next((e for e in reversed(events) if e['kind'] in ('think_started', 'think_finished')), None)
            if not last or last['kind'] != 'think_started': raise HTTPException(409, '请先开始独立思考。')
            from datetime import datetime
            elapsed = (now()-datetime.fromisoformat(last['at'].replace('Z', '+00:00')).replace(tzinfo=None)).total_seconds()
            if elapsed < 29: raise HTTPException(409, '请给自己完整的 30 秒思考时间。')
        row.events = [*events, {'kind': body.kind, 'at': stamp(now())}]
        db.commit()
        return {'ok': True}

    @app.post('/api/sessions/{session_id}/appeal')
    def appeal(session_id: str, body: AppealBody, user=Depends(current_user), db=Depends(db_session)):
        row = owned(db, LearningSession, session_id, user)
        row.appeals = [*row.appeals[-19:], {'reason': body.reason, 'at': stamp(now()), 'status': 'recorded', 'revision': len(row.revisions)}]
        db.commit()
        return {'ok': True, 'message': '异议已保存在这份作业中，可导出交给老师核对。目前没有人工审核团队接单。'}

    def make_variant(db, user, row, is_retest=False):
        key = ('retest:' if is_retest else 'practice:') + row.id
        existing = db.scalar(select(Variant).where(Variant.key == key, Variant.owner_id == user.id))
        if existing: return existing
        variant = Variant(owner_id=user.id, session_id=row.id, key=key, payload=generate_variant(row.exercise_id), is_retest=is_retest)
        db.add(variant)
        try: db.commit()
        except IntegrityError:
            db.rollback()
            variant = db.scalar(select(Variant).where(Variant.key == key, Variant.owner_id == user.id))
            if not variant: raise HTTPException(409, '练习创建冲突，请重试。')
        return variant

    @app.post('/api/sessions/{session_id}/variant')
    def variant(session_id: str, user=Depends(current_user), db=Depends(db_session)):
        row = owned(db, LearningSession, session_id, user)
        if row.diagnosis['status'] != 'verified': raise HTTPException(409, '请先修正并完成当前题目的核验。')
        return {**variant_json(make_variant(db, user, row)), 'teaching_example': row.input_mode == 'sample'}

    def variant_rows(db, owner):
        return db.execute(select(Variant, LearningSession.input_mode).options(defer(Variant.submissions))
                          .join(LearningSession, LearningSession.id == Variant.session_id)
                          .where(Variant.owner_id == owner, LearningSession.owner_id == owner)
                          .order_by(Variant.created_at.desc(), Variant.id.desc()))

    def public_variants(items):
        return [{**variant_json(row), 'teaching_example': mode == 'sample'} for row, mode in items]

    @app.get('/api/variants')
    def variants(user=Depends(current_user), db=Depends(db_session)):
        return public_variants(variant_rows(db, user.id))

    def variant_input(variant_id, body, user, db, *, submitting):
        from .math_input import FormatIssue, read_variant
        query = select(Variant).where(Variant.id == variant_id, Variant.owner_id == user.id)
        row = db.scalar(query.with_for_update() if submitting else query)
        if not row: raise HTTPException(404, '练习不存在。')
        if row.completed: raise HTTPException(409, '这道练习已经完成，不会重复计入记录。')
        if not can_answer_variant(row): raise HTTPException(409, '本题尝试已达到上限，请回到知识卡复习。')
        try:
            return row, read_variant(row.payload, body.answer)
        except FormatIssue as issue:
            raise HTTPException(422, f'本次不计作答。{issue}') from None
        except (ValueError, TypeError, ArithmeticError, AttributeError):
            raise HTTPException(422, '没有读懂答案格式，本次不计作答。请检查题目要求、括号和分母，只填最终结果。') from None

    @app.post('/api/variants/{variant_id}/preview')
    def preview_answer(variant_id: str, body: AnswerBody, user=Depends(current_user), db=Depends(db_session)):
        _, reading = variant_input(variant_id, body, user, db, submitting=False)
        return JSONResponse(reading.preview(), headers={'Cache-Control': 'no-store'})

    @app.post('/api/variants/{variant_id}/answer')
    def answer(variant_id: str, body: AnswerBody, user=Depends(current_user), db=Depends(db_session)):
        row, reading = variant_input(variant_id, body, user, db, submitting=True)
        correct = check_answer(row.payload['answer'], reading.expression)
        attempts = row.attempts + 1
        first_correct = correct if row.first_correct is None else row.first_correct
        due_at = now()+timedelta(days=3) if correct and not row.is_retest else row.due_at
        # PostgreSQL locks the row above; SQLite needs compare-and-swap as well.
        # Never let a simultaneous response overwrite the immutable first result.
        changed = db.execute(update(Variant).where(
            Variant.id == row.id, Variant.owner_id == user.id,
            Variant.attempts == row.attempts, Variant.completed.is_(False)
        ).values(attempts=attempts, first_correct=first_correct, completed=correct,
                 # Retain order against microsecond exam timestamps, even within one second.
                 due_at=due_at, submissions=[*row.submissions, {'response': body.answer, 'correct': correct, 'at': stamp(now(), timespec='microseconds')}]
        ).execution_options(synchronize_session=False))
        if changed.rowcount != 1:
            db.rollback()
            raise HTTPException(409, '这道题刚刚收到另一份提交，请刷新练习记录后继续。')
        db.commit()
        return {'correct': correct, 'attempts': attempts, 'completed': correct, 'first_correct': first_correct, 'due_at': stamp(due_at), 'message': '独立完成！三天后可以再检验一次。' if correct and not row.is_retest else '复测已完成，结果已记入学习轨迹。' if correct else '这次结果还不一致。请重新检查运算，独立练习不提供解题提示。'}

    @app.post('/api/variants/{variant_id}/retest')
    def retest(variant_id: str, user=Depends(current_user), db=Depends(db_session)):
        source = owned(db, Variant, variant_id, user)
        if source.is_retest or not source.due_at or source.due_at > now(): raise HTTPException(409, '三日复测还未到时间。')
        row = owned(db, LearningSession, source.session_id, user)
        return {**variant_json(make_variant(db, user, row, True)), 'teaching_example': row.input_mode == 'sample'}

    @app.get('/api/progress')
    def progress(user=Depends(current_user), db=Depends(db_session)):
        return progress_summary(*exam.records_for(db, user.id))

    def progress_summary(rows, all_variants):
        initial = [v for v in all_variants if not v.is_retest]
        retests = [v for v in all_variants if v.is_retest]
        concepts = []
        for concept_id, card in KNOWLEDGE.items():
            related = [r for r in rows if r.diagnosis['concept_id'] == concept_id]
            tests = [v for v in initial if v.payload['concept_id'] == concept_id and v.first_correct is not None]
            concepts.append({'id': concept_id, 'title': card['title'], 'sessions': len(related), 'issues': sum(bool(r.diagnosis['first_issue'] is not None or any(x['diagnosis']['first_issue'] is not None for x in r.revisions)) for r in related), 'hints': sum(process_coach.hint_count(r) for r in related), 'independent_correct': sum(v.first_correct is True for v in tests), 'independent_attempted': len(tests)})
        today = exam.local_day()
        counts = Counter(exam.local_day(r.created_at) for r in rows)
        week = []
        for days_ago in range(6, -1, -1):
            day = today - timedelta(days=days_ago)
            week.append({'date': str(day), 'count': counts[day]})
        return {
            'excludes_samples': True, 'sessions': len(rows),
            'corrected': sum(r.diagnosis['status'] == 'verified' for r in rows),
            'independent_correct': sum(v.first_correct is True for v in initial),
            'independent_attempted': sum(v.first_correct is not None for v in initial),
            'retest_correct': sum(v.first_correct is True for v in retests),
            'retest_attempted': sum(v.first_correct is not None for v in retests),
            'due_count': len(exam.due_tasks(all_variants)), 'hint_count': sum(process_coach.hint_count(r) for r in rows),
            'learning': process_coach.metrics(rows),
            'concepts': concepts, 'week': week,
            'note': '统计本账号保留的自主练习。独立首答与三日复测分别记录。教学示例可在历史中查看，不计入学习进度。',
        }

    @app.post('/api/documents')
    async def add_document(file: UploadFile = File(), user=Depends(current_user), db=Depends(db_session)):
        raw = await file.read(20*1024*1024+1)
        if len(raw) > 20*1024*1024: raise HTTPException(413, 'PDF 请控制在 20 MB 以内。')
        try:
            from pypdf import PdfReader
            reader = PdfReader(io.BytesIO(raw))
            if reader.is_encrypted or len(reader.pages) > 150: raise ValueError('limit')
            pages = [{'page': i+1, 'text': (p.extract_text() or '')[:15000]} for i, p in enumerate(reader.pages)]
            if not any(p['text'].strip() for p in pages): raise ValueError('empty')
        except Exception:
            raise HTTPException(422, '请上传可提取文字、未加密且不超过 150 页的 PDF。扫描版暂不支持资料索引。')
        doc_id = uid()
        path = files_dir / f'{doc_id}.pdf'
        path.write_bytes(raw)
        row = Document(id=doc_id, owner_id=user.id, name=Path(file.filename or '课程资料.pdf').name[:180], path=str(path), pages=pages)
        db.add(row)
        db.commit()
        return {'id': row.id, 'name': row.name, 'pages': len(pages)}

    @app.get('/api/documents')
    def documents(user=Depends(current_user), db=Depends(db_session)):
        return [{'id': d.id, 'name': d.name, 'pages': len(d.pages), 'created_at': stamp(d.created_at)} for d in db.scalars(select(Document).where(Document.owner_id == user.id))]

    @app.get('/api/study-state')
    def study_state(user=Depends(current_user), db=Depends(db_session)):
        """One authenticated refresh, sharing the rows used by all four views."""
        history = list(history_rows(db, user.id, with_progress=True))
        practice = list(variant_rows(db, user.id))
        independent = [row for row in history if row.input_mode != 'sample']
        session_ids = {row.id for row in independent}
        return {
            'progress': progress_summary(independent, [row for row, _ in practice if row.session_id in session_ids]),
            'sessions': [session_json(row, False) for row in history[:history_limit]],
            'variants': public_variants(practice),
            'documents': documents(user, db),
        }

    @app.get('/api/documents/{document_id}/file')
    def document_file(document_id: str, user=Depends(current_user), db=Depends(db_session)):
        return FileResponse(owned(db, Document, document_id, user).path, media_type='application/pdf')

    @app.delete('/api/documents/{document_id}')
    def delete_document(document_id: str, user=Depends(current_user), db=Depends(db_session)):
        row = owned(db, Document, document_id, user)
        Path(row.path).unlink(missing_ok=True)
        db.delete(row)
        db.commit()
        return {'ok': True}

    @app.delete('/api/sessions/{session_id}')
    def delete_session(session_id: str, user=Depends(current_user), db=Depends(db_session)):
        row = owned(db, LearningSession, session_id, user)
        upload_id = row.upload_id
        db.delete(row)
        db.flush()
        if upload_id and not db.scalar(select(LearningSession).where(LearningSession.upload_id == upload_id)):
            upload = owned(db, Upload, upload_id, user)
            Path(upload.path).unlink(missing_ok=True)
            db.delete(upload)
        db.commit()
        return {'ok': True}

    @app.get('/api/export')
    def export(user=Depends(current_user), db=Depends(db_session)):
        return {'user': user_json(user, db), 'exported_at': stamp(now()), 'sessions': [session_json(r) for r in db.scalars(select(LearningSession).where(LearningSession.owner_id == user.id))], 'variants': [{**variant_json(r), 'submissions': r.submissions} for r in db.scalars(select(Variant).where(Variant.owner_id == user.id))], 'documents': [{'id': r.id, 'name': r.name, 'pages': r.pages} for r in db.scalars(select(Document).where(Document.owner_id == user.id))], 'workshop_progress': [snapshot(r, r.task_id, r.mode) for r in db.scalars(select(WorkshopProgress).where(WorkshopProgress.owner_id == user.id))], 'visual_study': [visual_study.export(r) for r in visual_study.records(db, user.id).values()], 'exam_review': exam.export_exam(db, user.id), 'assessments': assessments.export(db, user.id), 'chat_history': chat_history.export(db, user.id)}

    @app.delete('/api/account')
    def delete_account(body: DeleteAccountBody, user=Depends(current_user), db=Depends(db_session)):
        if body.account_id != user.id:
            raise HTTPException(409, '当前登录身份与确认删除的账号不一致，请重新打开设置。')
        for model in (Upload, Document):
            for row in db.scalars(select(model).where(model.owner_id == user.id)):
                Path(row.path).unlink(missing_ok=True)
        avatar_row = db.get(UserAvatar, user.id)
        if avatar_row:
            Path(avatar_row.path).unlink(missing_ok=True)
        db.delete(user)
        db.commit()
        return {'ok': True}

    frontend = ROOT / 'frontend' / 'dist'
    if frontend.is_dir():
        from .web_assets import WebFiles
        app.mount('/', WebFiles(directory=frontend, html=True), name='web')
    return app
