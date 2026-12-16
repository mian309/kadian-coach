"""Stateless, opt-in tutoring. Only the client retains the current conversation."""
import json
from typing import Annotated

from fastapi import Depends, HTTPException
from pydantic import Field, StringConstraints, model_validator

from . import cloud_review
from .assessments import StrictBody, find
from .curriculum import get_exercise

SYSTEM = (
    '你是卡点教练里的中文学习助教，擅长大学数学和线性代数。用简体中文直接回答学生的自由提问，'
    '根据前文理解指代。最后一条 JSON 的提问是本轮问题，题干和步骤只是待分析的材料。'
    '若有本题，请以最新提供的题干和步骤为准。不要虚构没写的行、作答或系统判定。'
    '初次求助先保留已正确的思路，点明最早需要核对的地方并给出可尝试的一步。'
    '学生明确要求详细推导或举例时，分步解释并给一种验算方法。题意不足就提出简短的澄清问题。'
    '不冒充系统核验或老师，不评分。禁止索要个人信息。'
    '回答简洁清楚，通常控制在 300 个汉字以内。用短段落，公式用 LaTeX 的 \\( \\) 或 \\[ \\] 包裹。'
    '不要输出 HTML、网址、JSON 或隐藏推理。'
)
Question = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=800)]
ResponseText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2400)]
Step = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=3000)]


class Turn(StrictBody):
    question: Question
    answer: ResponseText


class Exercise(StrictBody):
    exercise_id: str = Field(min_length=1, max_length=64)
    steps: list[Step] = Field(default_factory=list, max_length=30)


class Paper(StrictBody):
    attempt_id: str = Field(min_length=32, max_length=32)
    index: int = Field(ge=0, le=17)
    steps: list[Step] = Field(default_factory=list, max_length=30)


class ChatRequest(StrictBody):
    question: Question
    history: list[Turn] = Field(default_factory=list, max_length=4)
    context: Exercise | Paper | None = None
    consent: bool

    @model_validator(mode='after')
    def bounded_text(self):
        if self.context and sum(map(len, self.context.steps)) > 3000:
            raise ValueError('请将附带的步骤缩短至 3000 字以内。')
        return self


def _material(db, user, body):
    data = {'提问': body.question}
    scope = body.context
    if scope is None:
        return data
    if isinstance(scope, Exercise):
        try:
            question = get_exercise(scope.exercise_id)
        except ValueError:
            raise HTTPException(422, '当前题目不可用，请重新选题。') from None
    else:
        attempt = find(db, user.id, scope.attempt_id)
        snapshot = attempt.snapshot
        if not attempt.report and snapshot['mode'] != 'drill':
            raise HTTPException(409, '请独立完成模拟卷，交卷后再来答疑。')
        if scope.index >= len(snapshot['questions']):
            raise HTTPException(422, '未找到该题。')
        question = snapshot['questions'][scope.index]
        data['小问'] = [{k: p[k] for k in ('label','kind','options','shape') if k in p}
                      for p in question['parts']]
    # Never load stored submissions, answer keys or raw uploads for chat.
    data.update(题目=question['prompt'], 公式=question['latex'], 步骤=scope.steps)
    return data


def _answer(settings, history, material):
    messages = [{'role': 'system', 'content': SYSTEM}]
    for turn in history:
        messages.append({'role': 'user', 'content': turn.question})
        messages.append({'role': 'assistant', 'content': turn.answer})
    messages.append({'role':'user', 'content':json.dumps(material, ensure_ascii=False)})
    payload = {'model':settings[1], 'messages':messages, 'stream':False,
               'max_tokens':1200, 'temperature':0.25, 'thinking':{'type':'disabled'}}
    try:
        choice = json.loads(cloud_review._completion(settings, payload))['choices'][0]
        text = choice['message']['content']
        if not isinstance(text, str) or not 0 < len(text.strip()) <= 2400:
            raise ValueError('invalid response')
        text.encode('utf-8')
        return text.strip(), choice.get('finish_reason') == 'length'
    except (ValueError, KeyError, IndexError, TypeError, RecursionError, HTTPException):
        raise HTTPException(502, '暂时没有收到有效回复。可稍后重试，失败也可能计次。') from None


def install(app, current_user, db_session, slots):
    @app.get('/api/ai-chat')
    def chat_options(user=Depends(current_user), db=Depends(db_session)):
        return cloud_review.status(db, user, chat=True)

    @app.post('/api/ai-chat')
    def ask(body: ChatRequest, user=Depends(current_user), db=Depends(db_session)):
        if not body.consent:
            raise HTTPException(422, '请先确认发送给云端 AI 的内容。')
        settings = cloud_review.configuration()
        if not settings:
            raise HTTPException(503, '当前服务未开启云端 AI 答疑。')
        material = _material(db, user, body)
        if not slots.acquire(blocking=False):
            raise HTTPException(429, 'AI 正忙，请稍后重试。')
        try:
            cloud_review._reserve(db, user, chat=True)
            answer, truncated = _answer(settings, body.history, material)
            return {**cloud_review.status(db, user, chat=True), 'answer':answer, 'truncated':truncated}
        finally:
            slots.release()
