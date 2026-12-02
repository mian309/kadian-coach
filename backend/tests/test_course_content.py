"""Content contracts and independent exact arithmetic for the six-chapter extension.

The fixtures below are authored separately from the published lessons/questions.
They catch wrong keys, incorrect selected options, and missing mathematical
conditions without importing any exercise/grading implementation.
"""
from collections import Counter
from importlib import import_module, util
import re
from urllib.parse import urlparse

import pytest
import sympy as sp

from coach.course_catalog import NEW_TOPICS, TOPICS


@pytest.fixture(scope="module")
def course():
    assert util.find_spec("coach.course_content") is not None, "新增课程内容模块尚未实现"
    return import_module("coach.course_content")


def test_course_content_covers_exactly_the_twelve_new_topics(course):
    assert len(NEW_TOPICS) == 12
    assert set(course.COURSE_LESSONS) == set(course.COURSE_CARDS) == set(NEW_TOPICS)


@pytest.mark.parametrize("topic", NEW_TOPICS)
def test_lessons_have_complete_teaching_and_card_payloads(course, topic):
    lesson = course.COURSE_LESSONS[topic]
    for field in ("intro", "intuition", "formula"):
        assert isinstance(lesson[field], str) and lesson[field].strip()
    for field, count in (("conditions", 3), ("pitfalls", 3), ("recall", 3), ("examples", 2)):
        assert len(lesson[field]) == count
    assert 3 <= len(lesson["method"]) <= 5
    assert all(isinstance(s, str) and s.strip() for s in lesson["conditions"] + lesson["pitfalls"] + lesson["method"])
    assert lesson["keywords"] and len(set(lesson["keywords"])) == len(lesson["keywords"])
    for example in lesson["examples"]:
        assert set(example) == {"title", "prompt", "steps", "conclusion"}
        assert all(example[key].strip() for key in ("title", "prompt", "conclusion"))
        assert len(example["steps"]) >= 3
        assert all(set(step) == {"explanation", "latex"} and all(step.values()) for step in example["steps"])
    assert set(lesson["counterexample"]) == {"claim", "case", "reason"}
    assert all(lesson["counterexample"].values())
    assert all(set(item) == {"question", "answer"} and all(item.values()) for item in lesson["recall"])
    assert lesson["sources"]
    for source in lesson["sources"]:
        assert source["label"]
        parsed = urlparse(source["url"])
        assert parsed.scheme == "https"
        assert parsed.netloc in {"textbooks.math.gatech.edu", "ocw.mit.edu", "www.icourse163.org"}
    card = course.COURSE_CARDS[topic]
    assert set(card) == {"title", "exercise_id", "summary", "formula", "conditions", "pitfalls", "recall"}
    assert card["title"] == TOPICS[topic]["title"]
    assert card["exercise_id"] == topic + "-01"
    assert card["summary"]
    for field in ("formula", "conditions", "pitfalls", "recall"):
        assert card[field] == lesson[field]


def test_exam_papers_have_stable_unique_ids_and_balanced_answer_positions(course):
    assert set(course.COURSE_QUESTIONS) == {"A", "B"}
    seen_ids, seen_prompts = set(), set()
    for paper, questions in course.COURSE_QUESTIONS.items():
        assert len(questions) == 24
        assert Counter(q["concept_id"] for q in questions) == Counter({topic: 2 for topic in NEW_TOPICS})
        assert Counter(q["correct"] for q in questions) == Counter({i: 6 for i in range(4)})
        assert {q["id"] for q in questions} == {
            f"{topic}-{paper.lower()}{number}" for topic in NEW_TOPICS for number in (1, 2)
        }
        for question in questions:
            assert set(question) == {"id", "concept_id", "prompt", "options", "correct", "explanation"}
            assert question["id"] not in seen_ids
            assert question["prompt"] not in seen_prompts
            seen_ids.add(question["id"])
            seen_prompts.add(question["prompt"])
            assert len(question["options"]) == len(set(question["options"])) == 4
            assert all(isinstance(option, str) and option.strip() for option in question["options"])
            assert type(question["correct"]) is int and 0 <= question["correct"] < 4
            assert question["explanation"].strip()
            assert not re.search(r"(?:正确答案|答案是|答案为|正确选项)[：:]?", question["prompt"])


def _vector(values):
    return "(" + ",".join(str(value) for value in values) + ")ᵀ"


def _matrix(values):
    return "[" + ",".join("[" + ",".join(map(str, row)) + "]" for row in values.tolist()) + "]"


def _solution_type(matrix, rhs):
    if matrix.rank() < matrix.row_join(rhs).rank():
        return "无解"
    if matrix.rank() == matrix.cols:
        return "唯一解"
    return f"无穷多解，{matrix.cols - matrix.rank()} 个自由变量"


def _definiteness(matrix):
    eigenvalues = list(matrix.eigenvals())
    if all(value > 0 for value in eigenvalues):
        return "正定"
    if all(value < 0 for value in eigenvalues):
        return "负定"
    if all(value >= 0 for value in eigenvalues):
        return "半正定但非正定"
    return "不定"


def _independent_question_answers():
    m = sp.Matrix
    # Computations use only the problem data, never the production answer key.
    answers = {
        "determinant-properties-a1": str(m([[1, 2, 0], [0, 3, 1], [2, 0, 1]]).det()),
        "determinant-properties-a2": str(-2 * m([[1, 0, 0], [0, 1, 0], [0, 0, 5]]).det()),
        "determinant-properties-b1": str(m([[3, 0, 2], [1, 2, 0], [0, 1, 1]]).det()),
        "determinant-properties-b2": str((2 * sp.diag(1, 1, -2)).det()),
        "linear-systems-a1": _vector(m([[1, 1], [1, -1]]).inv() * m([5, 1])),
        "linear-systems-a2": _solution_type(sp.diag(1, 1, 0), m([0, 0, 1])),
        "linear-systems-b1": _solution_type(m([[1, 2], [2, 4]]), m([1, 3])),
        "linear-systems-b2": _solution_type(sp.eye(3).row_join(sp.zeros(3, 1)), m([1, 2, 3])),
        "homogeneous-systems-a1": str(len(sp.eye(3).row_join(sp.zeros(3, 2)).nullspace())),
        "homogeneous-systems-a2": _vector(m([[1, 2], [2, 4]]).nullspace()[0]),
        "homogeneous-systems-b1": "只有零解" if not sp.eye(5)[:, :4].nullspace() else "存在非零解",
        "homogeneous-systems-b2": "(2-t,t)ᵀ，t∈R",
        "linear-combination-a1": _vector(m([[1, 0], [0, 1], [1, 1]]).gauss_jordan_solve(m([2, -1, 1]))[0]),
        "linear-combination-a2": "不能表示" if m([[1, 2], [2, 4]]).row_join(m([1, 0])).rank() == 2 else "能表示",
        "linear-combination-b1": _vector(m([[1, 1], [2, -1]]).inv() * m([5, 4])),
        "linear-combination-b2": "无穷多组" if m([[1, 2], [1, 2]]).rank() == m([[1, 2, 3], [1, 2, 3]]).rank() < 2 else "唯一一组",
        "linear-independence-a1": "a+b-c=0",
        "linear-independence-a2": "一定线性相关",
        "linear-independence-b1": "k≠2",
        "linear-independence-b2": "一定线性相关",
        "basis-dimension-a1": _vector(m([[1, 1], [0, 2]]).inv() * m([5, 6])),
        "basis-dimension-a2": str(sp.eye(4)[:, :3].rank()),
        "basis-dimension-b1": str(len(m([[1, 1, 0], [0, 0, 1]]).nullspace())),
        "basis-dimension-b2": _vector(m([[0, 1], [1, 0]]) * m([2, -1])),
        "orthogonality-a1": _vector(m([1, 0]) * (m([1, 0]).dot(m([2, 3])) / m([1, 0]).dot(m([1, 0])))),
        "orthogonality-a2": "A 的列向量线性无关",
        "orthogonality-b1": _vector(m([1, 1]) * (m([1, 1]).dot(m([4, 0])) / m([1, 1]).dot(m([1, 1])))),
        "orthogonality-b2": str((m([[1, 1, 1]]) * m([1, 2, 6]))[0] / 3),
        "eigenvalues-a1": "、".join(str(value) for value in sorted(m([[1, 2], [2, 1]]).eigenvals())),
        "eigenvalues-a2": str(m([[2, 1, 0], [0, 2, 3], [0, 0, 5]]).eigenvals()[2]),
        "eigenvalues-b1": "、".join(str(value) for value in sorted(m([[0, 2], [3, 1]]).eigenvals())),
        "eigenvalues-b2": "det(A)=0",
        "eigenvectors-a1": _vector((m([[2, 1], [0, 3]]) - 3 * sp.eye(2)).nullspace()[0]),
        "eigenvectors-a2": str(len((4 * sp.eye(2) - 4 * sp.eye(2)).nullspace())),
        "eigenvectors-b1": _vector((m([[3, 0], [1, 2]]) - 3 * sp.eye(2)).nullspace()[0]),
        "eigenvectors-b2": "2v",
        "diagonalization-a1": _matrix(m([[1, 1], [0, 1]]).inv() * m([[1, 1], [0, 2]]) * m([[1, 1], [0, 1]])),
        "diagonalization-a2": "不能，特征空间维数为 1" if len((m([[1, 1], [0, 1]]) - sp.eye(2)).nullspace()) == 1 else "能",
        "diagonalization-b1": _matrix(m([[1, 0], [1, 1]]).inv() * m([[3, 0], [1, 2]]) * m([[1, 0], [1, 1]])),
        "diagonalization-b2": "可以，它本身就是对角矩阵" if sp.diag(4, 4, 1).is_diagonalizable() else "不能",
        "quadratic-form-a2": _matrix(sp.diag(3, 1).T * sp.eye(2) * sp.diag(3, 1)),
        "quadratic-form-b2": "CᵀAC",
        "positive-definite-a1": _definiteness(m([[2, 1], [1, 2]])),
        "positive-definite-a2": _definiteness(sp.diag(1, 0)),
        "positive-definite-b1": _definiteness(m([[1, 2], [2, 1]])),
        "positive-definite-b2": _definiteness(sp.diag(-2, -3)),
    }
    x, y = sp.symbols("x y", real=True)
    answers["quadratic-form-a1"] = _matrix(sp.hessian(3*x*x + 8*x*y + 2*y*y, (x, y)) / 2)
    answers["quadratic-form-b1"] = _matrix(sp.hessian(5*x*x - 6*x*y + y*y, (x, y)) / 2)
    return answers


@pytest.mark.parametrize("question_id,expected", list(_independent_question_answers().items()))
def test_every_selected_option_matches_independent_mathematics(course, question_id, expected):
    questions = {question["id"]: question for paper in course.COURSE_QUESTIONS.values() for question in paper}
    assert set(questions) == set(_independent_question_answers())
    question = questions[question_id]
    assert question["options"][question["correct"]] == expected


def _last_math(course, topic, number):
    return course.COURSE_LESSONS[topic]["examples"][number]["steps"][-1]["latex"]


def _pmatrix(values):
    matrix = sp.Matrix(values)
    return r"\begin{pmatrix}" + r"\\".join("&".join(sp.latex(value) for value in matrix.row(row)) for row in range(matrix.rows)) + r"\end{pmatrix}"


def test_determinant_and_system_example_results(course):
    for number, values in enumerate(([[2, 0, 1], [1, 3, 2], [0, 1, 1]], [[1, 2, 0], [3, 7, 1], [2, 4, 2]])):
        assert _last_math(course, "determinant-properties", number).endswith(f"={sp.Matrix(values).det()}")
    solution = sp.Matrix([[1, 1], [2, -1]]).inv() * sp.Matrix([4, 2])
    assert _pmatrix(solution) in _last_math(course, "linear-systems", 0)
    s, t = sp.symbols("s t", real=True)
    family = sp.Matrix([2-s-t, s, t])
    matrix = sp.Matrix([[1, 1, 1], [2, 2, 2]])
    assert matrix * family == sp.Matrix([2, 4])
    assert matrix.rank() == 1 and len(matrix.nullspace()) == 2
    assert _pmatrix([2, 0, 0]) in _last_math(course, "linear-systems", 1)
    for direction in ([-1, 1, 0], [-1, 0, 1]):
        assert _pmatrix(direction) in _last_math(course, "linear-systems", 1)


def test_homogeneous_and_vector_example_results(course):
    matrix = sp.Matrix([[1, 2, -1], [2, 4, -2]])
    for vector in matrix.nullspace():
        assert _pmatrix(vector) in _last_math(course, "homogeneous-systems", 0)
    matrix = sp.Matrix([[1, 1, 1], [0, 1, 1]])
    particular, direction = sp.Matrix([1, 1, 0]), sp.Matrix([0, -1, 1])
    assert matrix * particular == sp.Matrix([2, 1])
    assert matrix * direction == sp.zeros(2, 1)
    assert _pmatrix(particular) in _last_math(course, "homogeneous-systems", 1)
    assert _pmatrix(direction) in _last_math(course, "homogeneous-systems", 1)
    coefficients = sp.Matrix([[1, 1], [1, -1]]).inv() * sp.Matrix([4, 2])
    assert _pmatrix(coefficients) in _last_math(course, "linear-combination", 0)
    t = sp.symbols("t", real=True)
    assert sp.Matrix([[1, 2], [2, 4]]) * sp.Matrix([3-2*t, t]) == sp.Matrix([3, 6])
    assert r"c=3-2t,\quad d=t" in _last_math(course, "linear-combination", 1)


def test_independence_and_basis_example_results(course):
    matrix = sp.Matrix([[1, 0, 1], [0, 1, 1], [1, 1, 2]])
    assert matrix * sp.Matrix([1, 1, -1]) == sp.zeros(3, 1)
    assert "u+v-w=0" in _last_math(course, "linear-independence", 0)
    t = sp.symbols("t", real=True)
    assert set(sp.solve(sp.Matrix([[1, t], [t, 1]]).det(), t)) == {-1, 1}
    assert r"t\ne1" in _last_math(course, "linear-independence", 1)
    assert r"t\ne-1" in _last_math(course, "linear-independence", 1)
    matrix = sp.Matrix([[1, 1, 1]])
    basis = matrix.nullspace()
    assert len(basis) == 2
    for vector in basis:
        assert _pmatrix(vector) in _last_math(course, "basis-dimension", 0)
    coordinates = sp.Matrix([[1, 1], [1, -1]]).inv() * sp.Matrix([6, 2])
    assert _pmatrix(coordinates) in _last_math(course, "basis-dimension", 1)


def test_projection_and_least_squares_example_results(course):
    direction, vector = sp.Matrix([1, 1]), sp.Matrix([3, 1])
    projection = direction * (direction.dot(vector) / direction.dot(direction))
    assert direction.dot(vector - projection) == 0
    assert _pmatrix(projection) in _last_math(course, "orthogonality", 0)
    matrix, rhs = sp.Matrix([[1, 0], [1, 1], [1, 2]]), sp.Matrix([1, 2, 2])
    solution = (matrix.T * matrix).inv() * matrix.T * rhs
    residual = rhs - matrix * solution
    assert matrix.T * residual == sp.zeros(2, 1)
    assert residual.dot(residual) == sp.Rational(1, 6)
    assert _pmatrix(solution) in _last_math(course, "orthogonality", 1)


def test_eigenvalue_eigenvector_and_diagonalization_example_results(course):
    assert set(sp.Matrix([[4, 1], [2, 3]]).eigenvals()) == {2, 5}
    assert r"\lambda_1=2,\quad\lambda_2=5" in _last_math(course, "eigenvalues", 0)
    matrix = sp.Matrix([[2, 1, 0], [0, 2, 3], [0, 0, -1]])
    assert matrix.eigenvals() == {2: 2, -1: 1}
    assert r"\operatorname{tr}(A)=3,\quad\det A=-4" in _last_math(course, "eigenvalues", 1)
    eigenvector = (sp.Matrix([[3, 1], [0, 2]]) - 2 * sp.eye(2)).nullspace()[0]
    assert _pmatrix(eigenvector) in _last_math(course, "eigenvectors", 0)
    assert len((2 * sp.eye(3) - 2 * sp.eye(3)).nullspace()) == 3
    assert r"\dim E_2=3" in _last_math(course, "eigenvectors", 1)
    matrix, change = sp.Matrix([[2, 1], [0, 3]]), sp.Matrix([[1, 1], [0, 1]])
    assert _pmatrix(change.inv() * matrix * change) in _last_math(course, "diagonalization", 0)
    jordan = sp.Matrix([[2, 1], [0, 2]])
    assert len((jordan - 2 * sp.eye(2)).nullspace()) == 1
    assert not jordan.is_diagonalizable()
    assert r"\dim E_2=1<2" in _last_math(course, "diagonalization", 1)


def test_quadratic_form_and_definiteness_example_results(course):
    x, y, t = sp.symbols("x y t", real=True)
    symmetric = sp.hessian(2*x*x + 6*x*y + 5*y*y, (x, y)) / 2
    assert _pmatrix(symmetric) in _last_math(course, "quadratic-form", 0)
    matrix, change = sp.Matrix([[1, 1], [1, 3]]), sp.Matrix([[1, -1], [0, 1]])
    assert change.det() != 0
    assert _pmatrix(change.T * matrix * change) in _last_math(course, "quadratic-form", 1)
    matrix = sp.Matrix([[2, 1], [1, 2]])
    assert matrix[0, 0] > 0 and matrix.det() > 0 and matrix.is_positive_definite
    assert r"\lambda_1=1,\quad\lambda_2=3" in _last_math(course, "positive-definite", 0)
    assert sp.diag(1, 2).is_positive_definite
    assert sp.diag(1, 0).is_positive_semidefinite and not sp.diag(1, 0).is_positive_definite
    assert sp.diag(1, -1).is_indefinite
    for boundary in ("t>0", "t=0", "t<0"):
        assert boundary in _last_math(course, "positive-definite", 1)


def test_condition_questions_have_valid_counterexamples_to_shortcuts(course):
    # Positive determinant alone, or nonnegative leading minors, do not establish PSD.
    assert (-sp.eye(2)).det() > 0 and (-sp.eye(2)).is_negative_definite
    leading_zero = sp.diag(0, -1)
    assert leading_zero[0, 0] == leading_zero.det() == 0
    assert not leading_zero.is_positive_semidefinite
    # Real matrices need not have real eigenvalues; nonzero is essential for eigenvectors.
    rotation = sp.Matrix([[0, -1], [1, 0]])
    assert not any(value.is_real for value in rotation.eigenvals())
    assert sp.zeros(2, 1) == rotation * sp.zeros(2, 1)
    # A repeated root does not decide diagonalizability.
    assert (2 * sp.eye(2)).is_diagonalizable()
    assert not sp.Matrix([[2, 1], [0, 2]]).is_diagonalizable()
    # Pairwise nonproportional vectors can be dependent as a group.
    vectors = [sp.Matrix([1, 0]), sp.Matrix([0, 1]), sp.Matrix([1, 1])]
    assert all(sp.Matrix.hstack(vectors[i], vectors[j]).rank() == 2 for i, j in ((0, 1), (0, 2), (1, 2)))
    assert sp.Matrix.hstack(*vectors).rank() == 2
    # Rectangular / singular least-squares cases must not claim an invertible normal matrix.
    rank_deficient = sp.Matrix([[1, 2], [1, 2], [1, 2]])
    assert (rank_deficient.T * rank_deficient).det() == 0
    # Congruence can change eigenvalues even though inertia is unchanged.
    congruent = sp.diag(2, 1).T * sp.eye(2) * sp.diag(2, 1)
    assert congruent.eigenvals() != sp.eye(2).eigenvals()
    assert congruent.is_positive_definite
    # General-solution families must contain every free parameter and satisfy the equation.
    t = sp.symbols("t", real=True)
    assert sp.Matrix([[1, 1]]) * sp.Matrix([2-t, t]) == sp.Matrix([2])
    assert sp.Matrix([[1, 2], [2, 4]]) * sp.Matrix([-2, 1]) == sp.zeros(2, 1)
    assert len(course.COURSE_QUESTIONS["A"]) == 24
