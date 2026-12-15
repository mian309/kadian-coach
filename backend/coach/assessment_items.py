"""Typed answer boxes. Keys, worked solutions and rubrics stay on the server until submission."""

import re

import sympy as sp

from .course_catalog import TOPICS
from .engine import normalize, parse_value


def number(label, expected, points):
    return {'label': label, 'kind': 'number', 'points': points, 'expected': [str(expected)]}


def grid(label, rows, points, *, basis=False):
    """Basis vectors are columns; the learner may change their order, scale or mix them."""
    return {
        'label': label,
        'kind': 'basis' if basis else 'matrix',
        'points': points,
        'shape': [len(rows), len(rows[0])],
        'expected': [str(v) for row in rows for v in row],
    }


def pick(label, options, letter, points):
    return {'label': label, 'kind': 'choice', 'options': options, 'expected': [letter], 'points': points}


def _question(kind, topic, title, prompt, latex, parts, guide, solution, trap, criteria=None):
    return {
        'kind': kind,
        'topic': topic,
        'chapter': TOPICS[topic]['chapter_id'],
        'title': title,
        'prompt': prompt,
        'latex': latex,
        'parts': parts,
        'guide': guide,
        'solution': solution,
        'trap': trap,
        'criteria': [{'points': p, 'label': label} for p, label in (criteria or [])],
        'points': sum(p['points'] for p in parts) + sum(p for p, _ in criteria or []),
    }


def choice(topic, prompt, latex, options, letter, why, trap):
    return _question(
        'choice',
        topic,
        '单项选择',
        prompt,
        latex,
        [pick('选择正确的一项', options, letter, 3)],
        '',
        [why],
        trap,
    )


def fill(topic, prompt, latex, label, expected, why, trap):
    return _question('fill', topic, '填空', prompt, latex, [number(label, expected, 3)], '', [why], trap)


def work(topic, title, prompt, latex, parts, guide, solution, trap):
    return _question('work', topic, title, prompt, latex, parts, guide, solution, trap)


def proof(topic, title, prompt, latex, criteria, guide, solution, trap):
    return _question('proof', topic, title, prompt, latex, [], guide, solution, trap, criteria)


def public_question(q, *, guided=False):
    result = {k: q[k] for k in ('kind', 'topic', 'chapter', 'title', 'prompt', 'latex', 'points')}
    result['parts'] = [{k: v for k, v in part.items() if k != 'expected'} for part in q['parts']]
    if guided:
        result['guide'] = q['guide']
    return result


_FULL_WIDTH = str.maketrans('０１２３４５６７８９＋－＊／．（）＾⁄', '0123456789+-*/.()^/')
_SUPERSCRIPT = str.maketrans('⁰¹²³⁴⁵⁶⁷⁸⁹⁻⁺', '0123456789-+')


def value_of(text):
    """Use the existing exact arithmetic evaluator, with a much smaller scalar grammar."""
    if not isinstance(text, str) or len(text) > 80:
        raise ValueError('请填简短的数值或分数。')
    # NFKC would turn 2⁴ into 24 and (−2)⁻¹ into (−2)−1. Restrict conversions to
    # the notations we actually support. Indices and circled digits are not scalars.
    if re.search('[₀-₉]', text):
        raise ValueError('请填写数值，不要把下标写入得分格。')
    text = re.sub(
        r'[⁻⁺]?[⁰¹²³⁴⁵⁶⁷⁸⁹]+',
        lambda m: '^(' + m[0].translate(_SUPERSCRIPT) + ')',
        text.translate(_FULL_WIDTH),
    )
    expr = normalize(text)
    if (
        not re.fullmatch(r'[0-9.()+*/ \-]+', expr)
        or expr.count('**') > 1
        or expr.count('/') > 8
        or len(expr) > 120
    ):
        raise ValueError('请只填写数值、分数或简单算式。')
    result = parse_value(expr)
    if not isinstance(result, sp.Rational):
        raise ValueError('结果应为有理数。')
    return result


def _state(part, actual):
    expected = part['expected']
    if not any(actual):
        return 'blank'
    if len(actual) != len(expected) or not all(actual):
        return 'incomplete'
    if part['kind'] == 'choice':
        return 'correct' if actual == expected else 'wrong'
    try:
        submitted = [value_of(v) for v in actual]
    except (ValueError, TypeError, ArithmeticError, AttributeError):
        return 'format'
    key = [value_of(v) for v in expected]
    if part['kind'] == 'basis':
        rows, cols = part['shape']
        goal = sp.Matrix(rows, cols, key)
        given = sp.Matrix(rows, cols, submitted)
        correct = given.rank() == cols and goal.row_join(given).rank() == cols
    else:
        correct = submitted == key
    return 'correct' if correct else 'wrong'


def grade(question, answer):
    """No model or self-evaluation in this path. Only award points for checkable answers."""
    cells = answer.get('cells', [])
    parts = []
    for i, part in enumerate(question['parts']):
        raw = [v.strip() for v in cells[i]] if i < len(cells) else []
        state = _state(part, raw)
        parts.append(
            {
                'state': state,
                'expected': part['expected'],
                'earned': part['points'] if state == 'correct' else 0,
            }
        )
    return {
        'parts': parts,
        'earned': sum(p['earned'] for p in parts),
        'manual': sum(c['points'] for c in question['criteria']),
        'criteria': question['criteria'],
        'solution': question['solution'],
        'trap': question['trap'],
    }
