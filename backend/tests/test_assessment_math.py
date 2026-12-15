"""Independent exact oracles: recompute from the givens, never from the worked explanations."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest
import sympy as s
from coach.assessment_bank import PACKS
from coach.assessment_drills import (
    DETERMINANTS,
    EIGEN,
    MATRICES,
    QUADRATIC,
    SYSTEMS,
    VECTORS,
)
from coach.assessment_papers import PAPER_A, PAPER_B, PAPER_C
from sympy import Matrix as M
from sympy import Rational as R
from sympy import eye


def verify(question, *results):
    assert len(results) == len(question['parts'])
    for part, result in zip(question['parts'], results):
        actual = part['expected']
        if part['kind'] == 'choice':
            assert actual == [result], question['prompt']
        elif part['kind'] == 'number':
            assert R(actual[0]) == result, question['prompt']
        else:
            key = M(*part['shape'], [R(v) for v in actual])
            if part['kind'] == 'basis':
                assert key.rank() == key.cols == result.cols == result.rank() == key.row_join(result).rank()
            else:
                assert key == result, question['prompt']


def kernel(a):
    return M.hstack(*a.nullspace())


def test_drill_determinants_and_matrices():
    a = M([[1, 1, 1], [1, 2, 4], [1, 4, 16]])
    verify(DETERMINANTS[0], a.det(), sum(a.cofactor(1, i) for i in range(3)))
    a = M([[2, 0, 1, 0], [0, 1, 0, 2], [3, 0, 4, 0], [0, 5, 0, 3]])
    verify(DETERMINANTS[1], a[::2, ::2].det(), a[1::2, 1::2].det(), a.det())
    t = s.Symbol('t')
    a = (t - 1) * eye(4) + s.ones(4)
    x, y = sorted(s.solve(a.det(), t))
    verify(DETERMINANTS[2], x, a.subs(t, x).rank(), y, a.subs(t, y).rank())
    a = s.diag(1, 1, -2)
    verify(DETERMINANTS[3], a.adjugate().det(), (2 * a.inv()).det(), (a.adjugate() * 2 * a.inv()).det())

    def tri(n):
        return M(n, n, lambda i, j: {0: 3, 1: 1, -1: 2}.get(j - i, 0)).det()

    u, v = M([[tri(1), 1], [tri(2), tri(1)]]).inv() * M([tri(2), tri(3)])
    verify(DETERMINANTS[4], u, v, tri(4), tri(10))

    a, b, c = M([[1, 2], [0, 1]]), M([[2, 1], [0, 1]]), M([[10, 4], [4, 2]])
    verify(MATRICES[0], c * b.inv(), a.inv() * c * b.inv())
    a = M([[1, 1, 1], [1, t, 3], [2, 3, t + 2]])
    roots = sorted(s.solve(a.det(), t))
    assert all(a.subs(t, z).rank() == 2 for z in roots)
    verify(MATRICES[1], a[2, 1] - 2 * a[0, 1], *roots)
    coefficients = M([[1, 1], [1, 2]]).inv()
    verify(MATRICES[2], *(coefficients * M([1, R(1, 2)])), *(coefficients * M([1, 128])))
    a = M([[2, 1, 1, 2], [0, 1, 3, 0], [0, 0, 1, 0], [0, 0, 0, 1]]).inv()
    verify(MATRICES[3], a[:2, 2:], a.det())
    n = M([1, 2, -1]) * M([[2, 1, 1]])
    a = eye(3) + t * n
    (root,) = s.solve(a.det(), t)
    inv = a.subs(t, 1).inv()
    verify(MATRICES[4], root, a.subs(t, root).rank(), (inv - eye(3))[0, 1] / n[0, 1], inv.det())


def test_drill_systems_and_vectors():
    a = M([[1, 2, -1], [2, 4, -2], [1, -1, 2]])
    verify(SYSTEMS[0], a.rank(), M([*a[:, :2].gauss_jordan_solve(M([3, 6, 0]))[0], 0]), kernel(a))
    a = M([[1, 1, 1, 1], [0, 1, 2, -1]])
    verify(SYSTEMS[1], 4 - a.rank(), kernel(a))
    b = M([1, -1, 0])
    assert s.ones(3).row_join(b).rank() > 1
    assert (s.ones(3) - 3 * eye(3)).row_join(b).rank() == 2
    verify(SYSTEMS[2], 'C', 'B', (s.ones(3) + eye(3)).inv() * b)
    a = M([[1, 1, 0], [0, 1, 1]])
    v = a.pinv() * M([1, 2])
    verify(SYSTEMS[3], M([[1, 2, 1]]).dot(v), len(a.nullspace()), v)
    t = s.Symbol('t')
    a = M([[1, 1, 0, 0], [0, 1, 1, 0], [0, 0, 1, 1], [1, 0, 0, t]])
    (root,) = s.solve(a.det(), t)
    k = kernel(a.subs(t, root))
    verify(SYSTEMS[4], root, k.cols, k)
    a = M([[1, 1, 0], [0, 1, 1], [1, 0, 1]])
    verify(VECTORS[0], a.det(), a.inv() * M([1, 2, 5]))
    n, v = M([1, 1, -1]), M([2, 1, 1])
    verify(VECTORS[1], v - v.project(n), v.project(n).dot(v.project(n)))
    a, b = M([[1, 1, 1]]), M([[1, -1, 0]])
    k = kernel(a.col_join(b))
    verify(VECTORS[2], k.cols, k, kernel(a).row_join(kernel(b)).rank())
    u, v, b = M([1, 1, 0]), M([1, 0, 1]), M([2, 1, 1])
    w = v - v.project(u)
    verify(VECTORS[3], v.project(u)[0], w, b.dot(w) / w.dot(w))
    a, b = M([[1, 0], [1, 1], [1, 2]]), M([1, 2, 4])
    x = a.pinv() * b
    verify(VECTORS[4], *x, (a * x - b).norm() ** 2, M([1, 3]).dot(x))


def test_drill_spectra_and_forms():
    a = M([[2, 0, 1], [0, 2, 1], [0, 0, 4]])
    verify(EIGEN[0], *sorted(a.eigenvals()), kernel(a - 2 * eye(3)), 'A' if a.is_diagonalizable() else 'B')
    a = M([[2, 1], [1, 2]])
    verify(EIGEN[1], *sorted(a.eigenvals(), reverse=True), a**5)
    t = s.Symbol('t')
    a = M([[1, t, 1], [0, 1, 2], [0, 0, 3]]) - eye(3)
    (root,) = s.solve(a[:2, 1:].det(), t)
    verify(EIGEN[2], root, len(a.subs(t, root).nullspace()), len(a.subs(t, 2).nullspace()))
    roots = sorted(s.solve(t**2 - 5 * t + 6, t))
    a = s.diag(1, *roots)
    verify(EIGEN[3], *roots, (a - eye(3)).det(), (a * a).trace())
    n = M([[0, 1, 0], [0, 0, 1], [0, 0, 0]])
    verify(EIGEN[4], next(i for i in range(1, 4) if (n**i).is_zero_matrix), *((2 * eye(3) + n) ** 8)[0, :])
    x, y, z = s.symbols('x y z')
    a = s.hessian(2 * x * x + 4 * x * y + 5 * y * y - 2 * y * z + z * z, (x, y, z)) / 2
    verify(QUADRATIC[0], a, a[:2, :2].det(), a.det())
    f = x * x + 4 * x * y + 4 * y * y - 2 * x * z - 4 * y * z - 3 * z * z
    a = s.hessian(f, (x, y, z)) / 2
    spectrum = list(a.eigenvals())
    verify(
        QUADRATIC[1],
        s.expand(f - (x + 2 * y - z) ** 2).coeff(z, 2),
        a.rank(),
        sum(1 for e in spectrum if e > 0),
        sum(1 for e in spectrum if e < 0),
    )
    a = M([[2, t, 0], [t, 2, 0], [0, 0, t + 1]])
    assert s.reduce_inequalities([a[:i, :i].det() > 0 for i in range(1, 4)], t).as_set() == s.Interval.open(
        -1, 2
    )
    for val in (-1, 2):
        assert a.subs(t, val).is_positive_semidefinite and a.subs(t, val).rank() == 2
    verify(QUADRATIC[2], -1, 2, 'B', 'C')
    pivots = [R(a, b) for a, b in zip([-2, -6, 12], [1, -2, -6])]
    verify(QUADRATIC[3], *pivots, sum(1 for v in pivots if v < 0))
    f = 2 * x * x + 2 * x * y + 2 * y * y + 3 * z * z
    g = f.subs(z, 1 - x - y)
    point = s.solve([g.diff(x), g.diff(y)], (x, y))
    assert s.hessian(g, (x, y)).is_positive_definite
    verify(
        QUADRATIC[4],
        M([x, y, 1 - x - y]).subs(point),
        g.subs(point),
        s.expand(f.subs({x: t, y: -t, z: 1})).coeff(t, 2) / 4,
    )


def test_paper_a():
    questions = PAPER_A
    for question, answer in zip(questions, 'DBCACD'):
        verify(question, answer)
    t = s.Symbol('t')
    for question, result in zip(
        questions[6:],
        [
            M([[3, -2], [4, 1]]).det(),
            M([[2, 1], [0, 3]]).inv()[0, 1],
            7 - 3,
            s.solve(M([t, 2, 1]).dot(M([1, -1, 4])), t)[0],
            5 - (2 - 1),
            R(-6, 2),
        ],
    ):
        verify(question, result)
    a = M([[1, 2, 3], [2, -1, 0], [0, 4, 1]])
    verify(questions[12], a.cofactor(0, 2), a.cofactor(2, 2), a.det())
    a = M([[1, 2], [3, 5]])
    verify(questions[13], a[1, 1] - 3 * a[0, 1], a.inv())
    a = M([[1, 1, 1], [2, -1, 1], [3, 0, 2]])
    verify(questions[14], a.rank(), M([*a[:, :2].gauss_jordan_solve(M([4, 2, 6]))[0], 0]), kernel(a))
    a = M([[1, 0, 2], [1, 1, 1], [0, 2, -2]])
    verify(questions[15], a[:2, :2].det(), *a[:, :2].gauss_jordan_solve(a[:, 2])[0], a.rank())
    a = M([[4, 1], [2, 3]])
    x, y = sorted(a.eigenvals())
    verify(
        questions[16],
        x,
        kernel(a - x * eye(2)),
        y,
        kernel(a - y * eye(2)),
        'A' if a.is_diagonalizable() else 'B',
    )


def test_paper_b():
    q = PAPER_B
    for question, answer in zip(q, 'ABCBDB'):
        verify(question, answer)
    u, v = M([3, 1, -1]), M([1, 1, 0])
    a = s.diag(-1, 2, 4)
    for question, result in zip(
        q[6:],
        [
            M([[0, 1, 2], [2, 1, 3], [4, -1, 5]]).cofactor(1, 0),
            min(3, 2),
            3 * (-3),
            u.project(v).norm() ** 2,
            (a * a + eye(3)).det(),
            s.floor(s.sqrt(15)),
        ],
    ):
        verify(question, result)
    a, b = M([[3, 1], [1, 2]]) - eye(2), M([[1, 2], [3, 1]])
    verify(q[12], a.det(), a.inv() * b)
    t = s.Symbol('t')
    a, b = M([[1, 1, 1], [1, t + 1, 1], [1, 1, t]]), M([2, 2 + t, 3])
    assert sorted(s.solve(a.det(), t)) == [0, 1]
    aug = a.row_join(b)
    assert aug.subs(t, 0).rank() == a.subs(t, 0).rank() < 3
    assert aug.subs(t, 1).rank() > a.subs(t, 1).rank()
    verify(q[13], 'C', 'A', 'B', a.subs(t, 2).inv() * b.subs(t, 2))
    a, b = M([[1, 1, 1, 1]]), M([[1, -1, 0, 0]])
    k = kernel(a.col_join(b))
    verify(q[14], k.cols, k, kernel(a).row_join(kernel(b)).rank())
    p = M([[1, 1], [0, 1]])
    a = p * s.diag(-1, 3) * p.inv()
    m = a**3 - 2 * a**2
    verify(q[15], a, m.det(), m.trace())
    x, y, z = s.symbols('x y z')
    f = x * x + 2 * x * y - 2 * x * z + 3 * y * y + 2 * y * z + z * z
    a, b, c, d, e, _ = [R(part['expected'][0]) for part in q[16]['parts']]
    assert s.expand(f - (x + a * y + b * z) ** 2 - c * (y + d * z) ** 2 - e * z * z) == 0
    verify(q[16], a, b, c, d, e, sum(1 for w in (1, c, e) if w > 0))


def test_paper_c():
    q = PAPER_C
    for question, answer in zip(q, 'BCACDB'):
        verify(question, answer)
    a = s.diag(1, 2, 3)
    for question, result in zip(
        q[6:],
        [
            (2 * a.inv() - a).det(),
            4 // 2,
            (5 - 3) + 1,
            6 - (4 + 4 - 6),
            s.diag(1, -2, 4).adjugate().trace(),
            M([[1, 1, 0], [0, 1, 1], [-1, 0, 1]]).rank(),
        ],
    ):
        verify(question, result)
    t = s.Symbol('t')
    polynomial = M([[1, 1, 1], [-1, 2, t], [1, 4, t * t]]).det()
    verify(q[12], *s.Poly(polynomial, t).all_coeffs(), polynomial.subs(t, 5))
    a = M([[0, 1], [0, 0]])
    x = M(2, 2, s.symbols('x:4'))
    solution = s.solve([*(a * x - x * a - M([[2, 4], [0, t]])), x.trace(), x[0, 1] - 1], (*list(x), t))
    verify(q[13], solution[t], x.subs(solution))
    a = M([[1, -1, 0], [0, 1, -1]])
    v = a.pinv() * M([1, 2])
    verify(q[14], M([2, -1, -1]).dot(v), kernel(a), v)
    n, b = M([1, 2, -1]), M([2, 1, 1])
    basis = kernel(n.T)
    p = basis * basis.pinv()
    verify(q[15], p, (b - p * b).norm() ** 2)
    a = M([[1, 1, 0], [1, 3, 2], [0, 2, t]])
    (root,) = s.solve(a.det(), t)
    a = a.subs(t, root)
    assert a.is_positive_semidefinite
    verify(q[16], root, a.rank(), a.rank(), kernel(a))


def test_equations_render_on_the_client():
    katex = Path(__file__).resolve().parents[2] / 'frontend' / 'node_modules' / 'katex'
    if not shutil.which('node') or not katex.exists():
        pytest.skip('Install the frontend dependencies to verify KaTeX')
    formulas = [q['latex'] for p in PACKS.values() for q in p['questions'] if q['latex']]
    program = """const k=require(process.argv[1]);
        const items=JSON.parse(require('fs').readFileSync(0,'utf8'));
        for (const f of items) k.renderToString(f,{throwOnError:true,strict:'error',maxExpand:100,displayMode:true});"""
    subprocess.run(['node', '-e', program, str(katex)], input=json.dumps(formulas), text=True, check=True)
