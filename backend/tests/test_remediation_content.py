"""Public teaching contracts and independently derived mathematical witnesses.

The arithmetic fixtures are separate from the authored content.  Each result is
also checked against the published example, so a correct calculation detached
from an incorrect lesson cannot make this suite pass.
"""
from collections import Counter
from importlib import import_module, util
import json
from pathlib import Path
import re
import shutil
import subprocess
from urllib.parse import urlparse

import pytest
import sympy as sp

from coach.course_catalog import CHAPTERS, TOPICS
from coach.curriculum import EXERCISES


@pytest.fixture(scope="module")
def content():
    return import_module("coach.remediation_content") if util.find_spec("coach.remediation_content") else None


def _plain(matrix):
    return "[" + ",".join("[" + ",".join(map(str, row)) + "]" for row in sp.Matrix(matrix).tolist()) + "]"


def _pmatrix(matrix):
    matrix = sp.Matrix(matrix)
    return r"\begin{pmatrix}" + r"\\".join(
        "&".join(sp.latex(value) for value in matrix.row(row)) for row in range(matrix.rows)
    ) + r"\end{pmatrix}"


def _read_fraction_matrix(latex, index=0, symbols=()):
    """Read the fixed examples' scalar fractions without prescribing term order."""
    body = re.findall(r"\\begin\{pmatrix\}(.*?)\\end\{pmatrix\}", latex)[index]
    local_symbols = {str(symbol): symbol for symbol in symbols}
    return sp.Matrix([
        [sp.sympify(re.sub(r"\\frac\{([^{}]+)\}\{([^{}]+)\}", r"((\1)/(\2))", entry), locals=local_symbols)
         for entry in row.split("&")]
        for row in body.split(r"\\")
    ])


def _contains(text, *fragments):
    for fragment in fragments:
        assert fragment.replace(" ", "") in text.replace(" ", "")


def _counterexample(content, topic):
    return content.MISCONCEPTIONS[topic]["counterexample"]


def _case(content, case_id):
    return next(case for case in content.SYNTHESIS_CASES if case["id"] == case_id)


def _math(case, step):
    return case["steps"][step]["latex"]


def test_public_payload_covers_all_topics_and_one_case_per_chapter(content):
    assert content is not None, "补弱与迁移内容尚未实现"
    assert set(content.MISCONCEPTIONS) == set(TOPICS)
    cases = content.SYNTHESIS_CASES
    assert len(cases) == len({case["id"] for case in cases}) == 6
    assert Counter(case["chapter_id"] for case in cases) == Counter({chapter["id"]: 1 for chapter in CHAPTERS})
    # These values must be ordinary API payloads, without symbolic objects or persistence state.
    assert json.loads(json.dumps([content.MISCONCEPTIONS, cases])) == [content.MISCONCEPTIONS, cases]


@pytest.mark.parametrize("topic", TOPICS)
def test_misconception_has_all_six_chinese_teaching_fields(content, topic):
    entry = content.MISCONCEPTIONS[topic]
    assert set(entry) == {"claim", "missing_condition", "counterexample", "correction", "question", "answer"}
    assert all(isinstance(value, str) and value.strip() and re.search(r"[\u4e00-\u9fff]", value) for value in entry.values())


def test_cases_link_three_topics_two_real_exercises_and_specific_official_sources(content):
    exercises = {exercise["id"]: exercise for exercise in EXERCISES}
    for case in content.SYNTHESIS_CASES:
        assert set(case) == {"id", "chapter_id", "title", "summary", "concept_ids", "minutes", "context", "given", "steps", "transfer", "exercise_ids", "sources"}
        assert len(case["concept_ids"]) == len(set(case["concept_ids"])) == 3
        assert set(case["concept_ids"]) <= set(TOPICS)
        assert any(TOPICS[topic]["chapter_id"] == case["chapter_id"] for topic in case["concept_ids"])
        assert type(case["minutes"]) is int and case["minutes"] > 0
        assert all(isinstance(case[field], str) and case[field].strip() for field in ("id", "title", "summary", "context", "given"))
        assert len(case["steps"]) == 4
        for step in case["steps"]:
            assert set(step) == {"title", "explanation", "latex"}
            assert all(isinstance(value, str) and value.strip() for value in step.values())
        assert set(case["transfer"]) == {"question", "answer"}
        assert all(isinstance(value, str) and value.strip() for value in case["transfer"].values())
        assert len(case["exercise_ids"]) == len(set(case["exercise_ids"])) == 2
        for exercise_id in case["exercise_ids"]:
            assert exercise_id in exercises
            assert exercises[exercise_id]["concept_id"] in case["concept_ids"]
        assert case["sources"]
        for source in case["sources"]:
            assert set(source) == {"label", "url"} and source["label"].strip()
            url = urlparse(source["url"])
            assert url.scheme == "https"
            assert url.netloc in {"textbooks.math.gatech.edu", "www.math.brown.edu", "ocw.mit.edu"}
            assert url.path not in {"", "/", "/ila/", "/ila/overview.html"}


def test_zero_determinant_need_not_mean_a_zero_row(content):
    matrix = sp.Matrix([[2, 3], [4, 6]])
    assert matrix.det() == 0 and matrix.rank() == 1
    assert all(any(row) for row in matrix.tolist())
    _contains(_counterexample(content, "determinant"), _plain(matrix), "行列式为 0", "秩为 1")


def test_determinant_is_not_additive_in_the_whole_matrix(content):
    a, b = sp.diag(1, 2), sp.diag(2, 1)
    assert (a + b).det() == 9 != a.det() + b.det() == 4
    _contains(_counterexample(content, "determinant-properties"), _plain(a), _plain(b), "det(A+B)=9", "det(A)+det(B)=4")
    assert (2 * sp.diag(1, 1, 5)).det() == 40
    _contains(content.MISCONCEPTIONS["determinant-properties"]["answer"], "40")


def test_nonzero_matrices_can_have_zero_product(content):
    a, b = sp.Matrix([[1, 1], [0, 0]]), sp.Matrix([[1, 0], [-1, 0]])
    assert a != sp.zeros(2) and b != sp.zeros(2) and a * b == sp.zeros(2)
    _contains(_counterexample(content, "matrix-product"), _plain(a), _plain(b), "AB=0")


def test_row_operations_must_transform_the_right_hand_side(content):
    a, b = sp.Matrix([[1, 1], [1, -1]]), sp.Matrix([3, 1])
    elementary = sp.Matrix([[1, 0], [-1, 1]])
    original = a.inv() * b
    wrong = (elementary * a).inv() * b
    assert original == sp.Matrix([2, 1]) and wrong == sp.Matrix([sp.Rational(7, 2), -sp.Rational(1, 2)])
    assert a * wrong != b and (elementary * a).inv() * (elementary * b) == original
    _contains(_counterexample(content, "row-operation"), _plain(a), "(3,1)ᵀ", "(2,1)ᵀ", "(7/2,-1/2)ᵀ", "(3,-2)ᵀ")


def test_rectangular_left_inverse_is_not_a_two_sided_inverse(content):
    a, left = sp.Matrix([[1, 0], [0, 1], [1, 1]]), sp.Matrix([[1, 0, 0], [0, 1, 0]])
    assert left * a == sp.eye(2) and a * left != sp.eye(3)
    _contains(_counterexample(content, "invertibility"), _plain(a), _plain(left), _plain(a * left), "LA=I₂", "AL≠I₃")


def test_product_rank_can_drop_below_both_factor_ranks(content):
    a, b = sp.diag(1, 0), sp.diag(0, 1)
    assert a.rank() == b.rank() == 1 and (a * b).rank() == 0
    _contains(_counterexample(content, "rank"), _plain(a), _plain(b), "秩都为 1", "r(AB)=0")


def test_equal_coefficient_and_augmented_ranks_do_not_imply_unique_solution(content):
    a, b = sp.Matrix([[1, 2, 0], [0, 0, 1]]), sp.Matrix([3, 4])
    t = sp.symbols("t", real=True)
    assert a.rank() == a.row_join(b).rank() == 2 < a.cols
    assert a * sp.Matrix([3 - 2 * t, t, 4]) == b
    _contains(_counterexample(content, "linear-systems"), _plain(a), "(3,4)ᵀ", "(3-2t,t,4)ᵀ", "t∈R")


def test_nullity_counts_independent_directions_not_number_of_solutions(content):
    a, direction = sp.Matrix([[1, 1, 0], [0, 0, 1]]), sp.Matrix([-1, 1, 0])
    assert a.cols - a.rank() == len(a.nullspace()) == 1
    assert a * direction == sp.zeros(2, 1) and direction != sp.zeros(3, 1)
    _contains(_counterexample(content, "homogeneous-systems"), _plain(a), "t(-1,1,0)ᵀ", "无穷多")


def test_a_representable_vector_can_have_distinct_coefficient_lists(content):
    a, b = sp.Matrix([[1, 0, 1], [0, 1, 1]]), sp.Matrix([2, 3])
    first, second = sp.Matrix([2, 3, 0]), sp.Matrix([1, 2, 1])
    assert first != second and a * first == a * second == b
    _contains(_counterexample(content, "linear-combination"), _plain(a), "(2,3)ᵀ", "(2,3,0)ᵀ", "(1,2,1)ᵀ")


def test_pairwise_independence_does_not_imply_joint_independence(content):
    u, v, w = sp.Matrix([1, 1, 0]), sp.Matrix([0, 1, 1]), sp.Matrix([1, 2, 1])
    assert all(sp.Matrix.hstack(first, second).rank() == 2 for first, second in ((u, v), (u, w), (v, w)))
    assert sp.Matrix.hstack(u, v, w).rank() == 2 and u + v - w == sp.zeros(3, 1)
    _contains(_counterexample(content, "linear-independence"), "(1,1,0)ᵀ", "(0,1,1)ᵀ", "(1,2,1)ᵀ", "u+v-w=0")


def test_coordinates_depend_on_the_ordered_basis(content):
    p, x = sp.Matrix([[1, 2], [1, 1]]), sp.Matrix([5, 3])
    swap = sp.Matrix([[0, 1], [1, 0]])
    assert p.inv() * x == sp.Matrix([1, 2])
    assert (p * swap).inv() * x == sp.Matrix([2, 1])
    _contains(_counterexample(content, "basis-dimension"), "(1,1)ᵀ", "(2,1)ᵀ", "(5,3)ᵀ", "(1,2)ᵀ", "(2,1)ᵀ")


def test_individual_projection_sum_requires_orthogonal_directions(content):
    u, v, b = sp.Matrix([1, 0]), sp.Matrix([1, 1]), sp.Matrix([0, 1])
    wrong = u * (u.dot(b) / u.dot(u)) + v * (v.dot(b) / v.dot(v))
    a = sp.Matrix.hstack(u, v)
    correct = a * (a.T * a).inv() * a.T * b
    assert wrong == sp.Matrix([sp.Rational(1, 2), sp.Rational(1, 2)])
    assert correct == b and u.dot(b - wrong) == -sp.Rational(1, 2)
    _contains(_counterexample(content, "orthogonality"), "(1,0)ᵀ", "(1,1)ᵀ", "(0,1)ᵀ", "(1/2,1/2)ᵀ", "-1/2")


def test_real_entries_do_not_guarantee_real_eigenvalues(content):
    a = sp.Matrix([[0, -2], [2, 0]])
    assert a.eigenvals() == {-2 * sp.I: 1, 2 * sp.I: 1}
    assert sp.factor(a.charpoly().as_expr()) == a.charpoly().gen ** 2 + 4
    _contains(_counterexample(content, "eigenvalues"), _plain(a), "λ²+4", "2i", "-2i", "实数域")


def test_zero_solution_does_not_make_arbitrary_scalar_an_eigenvalue(content):
    a, zero = sp.diag(2, 5), sp.zeros(2, 1)
    assert a * zero == 7 * zero and (a - 7 * sp.eye(2)).det() == 10
    assert 7 not in a.eigenvals()
    _contains(_counterexample(content, "eigenvectors"), _plain(a), "7", "零向量", "10")


def test_repeated_eigenvalue_can_have_enough_eigenvectors(content):
    a = sp.Matrix([[3, 1, 0], [1, 3, 0], [0, 0, 2]])
    p = sp.Matrix([[1, 1, 0], [-1, 1, 0], [0, 0, 1]])
    assert a.eigenvals() == {2: 2, 4: 1}
    assert len((a - 2 * sp.eye(3)).nullspace()) == 2
    assert p.det() != 0 and p.inv() * a * p == sp.diag(2, 4, 2)
    _contains(_counterexample(content, "diagonalization"), _plain(a), "2 是二重根", "特征空间维数为 2", "可以对角化")


def test_congruence_preserves_inertia_but_can_change_eigenvalues(content):
    a, c = sp.diag(2, -1), sp.diag(2, 3)
    changed = c.T * a * c
    assert c.det() != 0 and changed == sp.diag(8, -9)
    assert set(a.eigenvals()) != set(changed.eigenvals())
    assert a.is_indefinite and changed.is_indefinite
    _contains(_counterexample(content, "quadratic-form"), _plain(a), _plain(c), _plain(changed), "一个正", "一个负")


def test_orthogonality_is_sufficient_not_necessary_for_accidental_equality(content):
    # A singular form can hide the part on which a nonorthogonal C stretches.
    a, c = sp.diag(1, 0), sp.diag(1, 2)
    assert c.det() != 0 and c.T * c != sp.eye(2)
    assert c.inv() * a * c == c.T * a * c == a
    correction = content.MISCONCEPTIONS["quadratic-form"]["correction"]
    assert "只有 C 是实正交矩阵" not in correction
    assert "若 C 是实正交矩阵" in correction and "C⁻¹=Cᵀ" in correction


def test_positive_diagonal_and_determinant_do_not_prove_positive_definiteness(content):
    a = sp.Matrix([[1, 2, 2], [2, 1, 2], [2, 2, 1]])
    witness = sp.Matrix([1, -1, 0])
    assert all(a[index, index] > 0 for index in range(3)) and a.det() == 5
    assert (witness.T * a * witness)[0] == -2
    assert a.eigenvals() == {5: 1, -1: 2} and a[:2, :2].det() == -3
    _contains(_counterexample(content, "positive-definite"), _plain(a), "行列式为 5", "(1,-1,0)ᵀ", "-2")


def test_sensor_case_checks_determinant_kernel_and_specific_noise_amplification(content):
    case = _case(content, "sensor-determinant")
    t, epsilon = sp.symbols("t epsilon", real=True)
    a = sp.Matrix([[1, 2, 1], [0, t, 1], [1, 2, 2]])
    reduced = a.copy()
    reduced[2, :] -= reduced[0, :]
    _contains(case["given"], _pmatrix(a), r"t\in\mathbb{R}")
    assert a.det() == t and reduced.det() == t
    _contains(_math(case, 0), _pmatrix(reduced), r"\det A_t=t")
    assert a.subs(t, 0).rank() == 2
    assert a.subs(t, 0).nullspace() == [sp.Matrix([-2, 1, 0])]
    _contains(_math(case, 1), _pmatrix([-2, 1, 0]), r"r(A_0)=2")
    assert a.subs(t, -2).det() == -2
    _contains(_math(case, 2), r"\det A_{-2}=-2", "|-2|=2")
    delta = a.inv() * sp.Matrix([0, epsilon, 0])
    _contains(_math(case, 3), _pmatrix(delta))
    assert delta.subs({epsilon: sp.Rational(1, 100), t: sp.Rational(1, 100)}) == sp.Matrix([-2, 1, 0])
    _contains(case["transfer"]["answer"], "(-2,1,0)ᵀ")


def test_coordinate_case_keeps_conversion_order_and_iteration_consistent(content):
    case = _case(content, "coordinates-pipeline")
    a, p = sp.Matrix([[1, 1], [0, 2]]), sp.Matrix([[1, 2], [1, 1]])
    c = sp.Matrix([2, -1])
    _contains(case["given"], _pmatrix(a), _pmatrix(p), _pmatrix(c))
    assert p.det() == -1 and p.inv() != p.T
    _contains(_math(case, 0), _pmatrix(p.inv()), _pmatrix(p * c))
    b = p.inv() * a * p
    assert b == sp.Matrix([[2, 1], [0, 1]])
    _contains(_math(case, 1), _pmatrix(a * p), _pmatrix(b))
    assert p * b * c == a * p * c == sp.Matrix([1, 2])
    _contains(_math(case, 2), _pmatrix(b * c), _pmatrix(a * p * c))
    assert b ** 2 == p.inv() * a ** 2 * p
    _contains(_math(case, 3), _pmatrix(b ** 2), _pmatrix(b ** 2 * c), _pmatrix(a ** 2 * p * c))
    swap = sp.Matrix([[0, 1], [1, 0]])
    assert swap.inv() * b * swap == sp.Matrix([[1, 0], [1, 2]])
    _contains(case["transfer"]["answer"], _plain(swap.inv() * b * swap), "(-1,2)ᵀ", "(-1,3)ᵀ")


def test_parameter_case_checks_all_consistency_branches_without_dividing_by_zero(content):
    case = _case(content, "parameter-consistency")
    t, s, u, v = sp.symbols("t s u v", real=True)
    a = sp.Matrix([[1, 1, 1], [2, 2, 2 + t], [1, 1 + t, 1]])
    b = sp.Matrix([1, 2 + s, 1])
    elementary = sp.Matrix([[1, 0, 0], [-2, 1, 0], [-1, 0, 1]])
    _contains(case["given"], _pmatrix(a), _pmatrix(b))
    assert a.det() == -t ** 2
    _contains(_math(case, 0), _pmatrix((elementary * a).row_join(elementary * b)))
    generic = sp.Matrix([1 - s / t, 0, s / t])
    assert sp.simplify(a * generic - b) == sp.zeros(3, 1)
    published_generic = _read_fraction_matrix(_math(case, 1), symbols=(s, t))
    assert sp.simplify(published_generic - generic) == sp.zeros(3, 1)
    assert sp.simplify(a * published_generic - b) == sp.zeros(3, 1)
    assert _read_fraction_matrix(_math(case, 1), index=1) == generic.subs({t: 2, s: 3})
    assert a.subs(t, 2) * generic.subs({t: 2, s: 3}) == b.subs(s, 3)
    singular = a.subs(t, 0)
    particular, first, second = sp.Matrix([1, 0, 0]), sp.Matrix([-1, 1, 0]), sp.Matrix([-1, 0, 1])
    assert singular.rank() == 1 and len(singular.nullspace()) == 2
    assert singular * (particular + u * first + v * second) == b.subs(s, 0)
    _contains(_math(case, 2), _pmatrix(particular), _pmatrix(first), _pmatrix(second))
    for nonzero in (-2, 1, 3):
        assert singular.row_join(b.subs(s, nonzero)).rank() == 2
    _contains(_math(case, 3), r"s\ne0", r"r(A_0)=1", r"r([A_0\mid b_s])=2")
    extra = singular.col_join(sp.Matrix([[0, 1, -1]]))
    assert extra.rank() == 2 and extra * sp.Matrix([1 - 2 * u, u, u]) == sp.Matrix([1, 2, 1, 0])
    _contains(case["transfer"]["answer"], "(1-2u,u,u)ᵀ", "一个自由参数")


def test_least_squares_case_separates_unique_projection_from_nonunique_coefficients(content):
    case = _case(content, "redundant-least-squares")
    a, b = sp.Matrix([[1, -1], [1, 0], [1, 1]]), sp.Matrix([1, 1, 4])
    _contains(case["given"], _pmatrix(a), _pmatrix(b))
    assert a.rank() == 2 and a.row_join(b).rank() == 3
    _contains(_math(case, 0), r"r(A)=2", r"r([A\mid b])=3")
    optimum = (a.T * a).inv() * a.T * b
    fitted, residual = a * optimum, b - a * optimum
    _contains(_math(case, 1), _pmatrix(a.T * a), _pmatrix(a.T * b), _pmatrix(optimum))
    assert fitted == sp.Matrix([sp.Rational(1, 2), 2, sp.Rational(7, 2)])
    assert a.T * residual == sp.zeros(2, 1) and residual.dot(residual) == sp.Rational(3, 2)
    _contains(_math(case, 2), _pmatrix(fitted), _pmatrix(residual), r"\frac{3}{2}")
    h, k = sp.symbols("h k", real=True)
    difference = b - a * (optimum + sp.Matrix([h, k]))
    assert sp.expand(difference.dot(difference)) == sp.Rational(3, 2) + 3 * h ** 2 + 2 * k ** 2
    _contains(_math(case, 2), r"3h^2+2k^2")
    redundant = a.row_join(2 * a[:, 0])
    s = sp.symbols("s", real=True)
    family = sp.Matrix([2 - 2 * s, sp.Rational(3, 2), s])
    assert redundant.rank() == 2 and (redundant.T * redundant).det() == 0
    assert redundant * family == fitted
    _contains(_math(case, 3), _pmatrix(redundant), _pmatrix(family))
    moved = b + residual
    assert (a.T * a).inv() * a.T * moved == optimum
    assert (moved - fitted).dot(moved - fitted) == 6
    _contains(case["transfer"]["answer"], "(2,3/2)ᵀ", "误差平方和变为 6")


def test_repeated_root_case_checks_eigenspace_jump_and_powers(content):
    case = _case(content, "repeated-eigenvalue")
    t, lam = sp.symbols("t lambda", real=True)
    a = sp.Matrix([[2, t, 1], [0, 2, 0], [0, 0, 3]])
    _contains(case["given"], _pmatrix(a))
    assert sp.factor((lam * sp.eye(3) - a).det()) == (lam - 2) ** 2 * (lam - 3)
    _contains(_math(case, 0), r"(\lambda-2)^2(\lambda-3)")
    assert len((a.subs(t, 0) - 2 * sp.eye(3)).nullspace()) == 2
    assert len((a.subs(t, 1) - 2 * sp.eye(3)).nullspace()) == 1
    assert (a - 3 * sp.eye(3)) * sp.Matrix([1, 0, 1]) == sp.zeros(3, 1)
    _contains(_math(case, 1), "t=0", r"t\ne0", _pmatrix([1, 0, 1]))
    p = sp.Matrix([[1, 0, 1], [0, 1, 0], [0, 0, 1]])
    assert p.det() == 1 and p.inv() * a.subs(t, 0) * p == sp.diag(2, 2, 3)
    _contains(_math(case, 2), _pmatrix(p), _pmatrix(sp.diag(2, 2, 3)))
    for n in range(1, 6):
        expected = sp.Matrix([[2 ** n, n * t * 2 ** (n - 1), 3 ** n - 2 ** n], [0, 2 ** n, 0], [0, 0, 3 ** n]])
        assert sp.simplify(a ** n - expected) == sp.zeros(3)
    assert a.subs(t, 1) ** 2 == sp.Matrix([[4, 4, 5], [0, 4, 0], [0, 0, 9]])
    _contains(_math(case, 3), "nt2^{n-1}", "3^n-2^n", _pmatrix(a.subs(t, 1) ** 2))
    close = a.subs(t, sp.Rational(1, 100))
    assert len((close - 2 * sp.eye(3)).nullspace()) == 1 and not close.is_diagonalizable()
    _contains(case["transfer"]["answer"], "1/100", "维数为 1", "不能对角化")


def test_congruence_case_verifies_completion_inertia_boundary_and_lost_direction(content):
    case = _case(content, "congruence-inertia")
    t = sp.symbols("t", real=True)
    a = sp.Matrix([[1, 1, 0], [1, 3, 2], [0, 2, t]])
    c = sp.Matrix([[1, -1, 1], [0, 1, -1], [0, 0, 1]])
    _contains(case["given"], _pmatrix(a))
    x1, x2, x3 = sp.symbols("x_1 x_2 x_3", real=True)
    x = sp.Matrix([x1, x2, x3])
    completed = (x1 + x2) ** 2 + 2 * (x2 + x3) ** 2 + (t - 2) * x3 ** 2
    assert sp.expand((x.T * a * x)[0] - completed) == 0
    _contains(_math(case, 0), r"(x_1+x_2)^2+2(x_2+x_3)^2+(t-2)x_3^2")
    assert c.det() == 1 and c.T * a * c == sp.diag(1, 2, t - 2)
    _contains(_math(case, 1), _pmatrix(c), _pmatrix(c.T * a * c))
    assert a.subs(t, 3).is_positive_definite
    assert a.subs(t, 2).is_positive_semidefinite and a.subs(t, 2).rank() == 2
    assert a.subs(t, 1).is_indefinite
    assert a.subs(t, 2).nullspace() == [sp.Matrix([1, -1, 1])]
    _contains(_math(case, 2), "t>2", "(3,0,0)", "t=2", "(2,0,1)", "t<2", "(2,1,0)", _pmatrix([1, -1, 1]))
    leading = [a[:index, :index].det() for index in range(1, 4)]
    assert leading == [1, 2, 2 * t - 4]
    assert a.subs(t, 3).trace() == 7 and (c.T * a * c).subs(t, 3).trace() == 4
    _contains(_math(case, 3), r"\Delta_1=1", r"\Delta_2=2", r"\Delta_3=2(t-2)", "=7", "=4")
    negative = c[:, 2]
    assert (negative.T * a.subs(t, 1) * negative)[0] == -1
    assert (c[:, :2].T * a.subs(t, 1) * c[:, :2]).is_positive_definite
    _contains(case["transfer"]["answer"], "(1,-1,1)ᵀ", "-1", "二维截面")


def test_every_published_formula_renders_with_katex(content):
    root = Path(__file__).resolve().parents[2]
    katex = root / "frontend" / "node_modules" / "katex"
    node = shutil.which("node")
    if not node or not katex.exists():
        pytest.skip("KaTeX rendering check requires installed frontend dependencies and Node.js")
    formulas = [formula for case in content.SYNTHESIS_CASES for formula in [case["given"], *(step["latex"] for step in case["steps"])]]
    program = "const k=require(process.argv[1]);let s='';process.stdin.on('data',c=>s+=c);process.stdin.on('end',()=>{const f=JSON.parse(s);for(const x of f)k.renderToString(x,{throwOnError:true,strict:'error'});console.log(f.length);});"
    result = subprocess.run([node, "-e", program, str(katex)], input=json.dumps(formulas), text=True, capture_output=True, check=False)
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "30"
