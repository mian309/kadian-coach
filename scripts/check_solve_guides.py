"""Check the real TypeScript guide formatters against all local diagnosis rules.

Run from the repository with the backend test dependencies and Node 22.18+.
No user account, API, hosted service or test answers in the web bundle.
"""
import json
from pathlib import Path
import subprocess
import sys

import sympy as sp

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'backend'), str(ROOT / 'backend/tests')]
from coach.curriculum import EXERCISES, list_exercises
from coach.engine import diagnose, parse_value
from test_course_exercises import independent_answer


def frontend(body, data):
    program = """
import { readFileSync } from 'node:fs';
import { guides } from './frontend/src/solveGuides.ts';
import { examples, exampleKey } from './frontend/src/parallelExamples.ts';
import { starter, resultLine } from './frontend/src/guideSteps.ts';
const data = JSON.parse(readFileSync(0, 'utf8'));
""" + body
    return json.loads(subprocess.check_output(
        ['node', '--experimental-transform-types', '--input-type=module', '-e', program],
        input=json.dumps(data).encode(), cwd=ROOT,
    ))


def answer(ex, env):
    kind = ex['kind']
    if kind == 'course':
        return independent_answer(ex['_check'])
    if kind == 'assumption':
        return '不能保证A可逆'
    if kind == 'row':
        a = env['A'].copy()
        a[1, :] += ex['factor'] * a[0, :]
        return a
    if kind == 'rank':
        return env['A'].rank()
    if kind == 'det':
        return env['A'].det()
    if kind == 'product':
        return env['A'] * env['B']
    raise AssertionError(kind)


def main():
    public = {ex['id']: ex for ex in list_exercises()}
    recipes = frontend("""
const keys = Object.entries(data).map(([id,e])=>exampleKey(id,e.concept_id));
if (keys.some(k=>!examples[k]) || Object.keys(examples).some(k=>!keys.includes(k)))
  throw Error('Missing or unreachable parallel example');
console.log(JSON.stringify({guides, count:new Set(keys).size}));
""", public)
    guides = recipes['guides']
    assert set(public) == set(guides), public.keys() ^ guides.keys()
    inputs = {}
    for ex in EXERCISES:
        name = ex['id']
        env = {key: sp.Matrix(rows) for key, rows in ex['matrices'].items()}
        expr = guides[name]['expr']
        if expr == 'row':
            initial = abs(ex['factor'])
        elif expr == 'given':
            initial = 0
        else:
            initial = parse_value(expr, env)
        value = answer(ex, env)
        matrix = isinstance(value, sp.MatrixBase)
        inputs[name] = dict(goal=public[name]['goal'], initial=str(initial), wrong=str(initial + 1),
                            cells=list(map(str, value)) if matrix else [str(value)],
                            width=value.cols if matrix else None)
    lines = frontend("""
const out = {};
for (const [id,d] of Object.entries(data)) {
  const {expr,shape} = guides[id];
  out[id] = [starter(expr,d.initial), expr==='given' ? 'A可逆' : starter(expr,d.wrong),
             resultLine(d.goal,shape,d.cells,d.width)];
}
console.log(JSON.stringify(out));
""", inputs)
    for ex in EXERCISES:
        name = ex['id']
        start, wrong, end = lines[name]
        assert start and wrong and end, (name, lines[name])
        for steps, status in [([start], 'in_progress'), ([wrong], 'needs_revision'),
                              ([start, end], 'verified'), ([wrong, end], 'needs_revision')]:
            result = diagnose(ex, steps)
            assert result['status'] == status, (name, steps, status, result['status'])
            if status == 'needs_revision':
                assert result['first_issue'] == 0, (name, steps)
    print(f"{len(lines)} exercises x 4 diagnosis paths passed, {recipes['count']} examples reachable.")


if __name__ == '__main__':
    main()
