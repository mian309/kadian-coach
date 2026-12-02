"""Independent numerical oracles for the six-chapter authored exercises."""
import json
from collections import Counter
from copy import deepcopy

import pytest
import sympy as sp

from coach.course_catalog import NEW_TOPICS, TOPICS
from coach.course_exercises import (
    COURSE_EXERCISES,
    build_variant,
    check_course_answer,
    diagnose_course,
    get_course_hints,
    public_exercise,
)


BY_ID = {item['id']: item for item in COURSE_EXERCISES}


def notation(value):
    return str(value.tolist()) if isinstance(value, sp.MatrixBase) else str(value)


def independent_answer(spec):
    """Compute from given quantities and the requested operation, never spec.value."""
    data = {name: sp.Matrix(rows) for name, rows in spec['matrices'].items()}
    a, b = data.get('A'), data.get('b')
    task, params = spec['task'], spec.get('parameters', {})
    if task == 'det_sparse':
        return a.det(method='berkowitz')
    if task == 'det_rows':
        changed = a.copy()
        changed.row_swap(0, 1)
        changed[2, :] = params['scale'] * changed[2, :]
        return changed.det(method='berkowitz')
    if task == 'det_scale':
        return (params['scale'] * a).det(method='berkowitz')
    if task == 'det_inverse_product':
        return (a.inv() * data['B']).det(method='berkowitz')
    if task in {'system_unique', 'system_particular', 'system_overdetermined',
                'combination_plane', 'combination_space', 'combination_redundant', 'basis_coordinates'}:
        solutions = sp.linsolve((a, b))
        coordinates = next(iter(solutions))
        free = set().union(*(entry.free_symbols for entry in coordinates))
        return sp.Matrix([entry.subs(dict.fromkeys(free, 0)) for entry in coordinates])
    if task == 'system_inconsistent':
        return sp.Matrix([[a.rank(), a.row_join(b).rank()]])
    if task in {'null_vector_plane', 'null_vector_space', 'dependence_relation'}:
        return a.nullspace()[0]
    if task in {'null_basis', 'dependence_basis', 'basis_kernel'}:
        return sp.Matrix.hstack(*a.nullspace())
    if task == 'null_dimension':
        return sp.Integer(len(a.nullspace()))
    if task == 'combination_reconstruct':
        return a * data['c']
    if task == 'independence_det':
        return a.det(method='berkowitz')
    if task in {'independence_rank', 'basis_dimension'}:
        return sp.Integer(len(a.columnspace()))
    if task == 'basis_columns':
        return sp.Matrix.hstack(*a.columnspace())
    if task == 'inner_product':
        return (data['u'].T * data['v'])[0]
    if task == 'projection_line':
        u = data['u']
        return u * (u.dot(b) / u.dot(u))
    if task == 'projection_plane':
        orthogonal = sp.GramSchmidt(a.columnspace())
        return sum((v * (v.dot(b) / v.dot(v)) for v in orthogonal), sp.zeros(a.rows, 1))
    if task == 'least_squares':
        return a.pinv() * b
    if task.startswith('spectrum_'):
        roots = a.charpoly().all_roots()
        return sp.Matrix([roots])
    if task == 'characteristic_coefficients':
        t = sp.Symbol('t')
        return sp.Matrix([sp.Poly((t * sp.eye(a.rows) - a).det(), t).all_coeffs()])
    if task in {'eigenvector_triangular', 'eigenvector_symmetric', 'eigenvector_defective'}:
        return (a - params['eigenvalue'] * sp.eye(a.rows)).nullspace()[0]
    if task == 'eigenbasis_repeated':
        return sp.Matrix.hstack(*(a - params['eigenvalue'] * sp.eye(a.rows)).nullspace())
    if task.startswith('diagonalize_'):
        return sp.Matrix.hstack(*(vector for _, _, basis in a.eigenvects() for vector in basis))
    if task == 'defective_dimension':
        return sp.Integer(len((a - params['eigenvalue'] * sp.eye(a.rows)).nullspace()))
    if task == 'quadratic_matrix2':
        c = data['C']
        return sp.Matrix([[c[0], c[1] / 2], [c[1] / 2, c[2]]])
    if task == 'quadratic_matrix3':
        c = data['C']
        return sp.Matrix([[c[0], c[3] / 2, c[4] / 2],
                          [c[3] / 2, c[1], c[5] / 2],
                          [c[4] / 2, c[5] / 2, c[2]]])
    if task == 'quadratic_congruence':
        return data['P'].T * a * data['P']
    if task == 'quadratic_value':
        return (data['x'].T * a * data['x'])[0]
    if task == 'leading_minors':
        return sp.Matrix([[a[:k, :k].det() for k in range(1, a.rows + 1)]])
    if task in {'inertia_semidefinite', 'inertia_indefinite'}:
        roots = a.charpoly().all_roots()
        return sp.Matrix([[sum(bool(v > 0) for v in roots), sum(bool(v < 0) for v in roots), roots.count(0)]])
    if task == 'positive_flag':
        return sp.Integer(1 if a.is_positive_definite else 0)
    raise AssertionError(f'No independent oracle for {task}')


def test_catalog_has_four_stable_exercises_per_topic():
    assert len(COURSE_EXERCISES) == len(BY_ID) == 48
    assert Counter(item['concept_id'] for item in COURSE_EXERCISES) == Counter(dict.fromkeys(NEW_TOPICS, 4))
    for concept in NEW_TOPICS:
        items = [BY_ID[f'{concept}-{i:02d}'] for i in range(1, 5)]
        assert {'基础', '进阶'} <= {item['difficulty'] for item in items}
        assert len({item['_check']['task'] for item in items}) == 4
        for item in items:
            assert item['chapter_id'] == TOPICS[concept]['chapter_id']
            assert item['kind'] == 'course'


@pytest.mark.parametrize('concept,answers', [
    ('determinant-properties', ['8', '-18', '-96', '1/2']),
    ('linear-systems', ['[[1],[2]]', '[[1],[2],[0]]', '[[1,2]]', '[[2],[1]]']),
    ('homogeneous-systems', ['[[-2],[1]]', '[[-1],[1],[1]]', '[[-1,-1],[1,0],[0,-1],[0,1]]', '2']),
    ('linear-combination', ['[[2],[-1]]', '[[1],[-1],[2]]', '[[2],[2],[0]]', '[[0],[2],[2]]']),
    ('linear-independence', ['2', '[[-1],[-1],[1]]', '2', '[[-1,-1],[-1,-2],[1,0],[0,1]]']),
    ('basis-dimension', ['[[1,0],[0,1],[1,1]]', '[[-1,-1],[-1,1],[1,0],[0,1]]', '[[1],[2],[-1]]', '3']),
    ('orthogonality', ['-2', '[[1],[2]]', '[[0],[1],[1]]', '[[5/6],[3/2]]']),
    ('eigenvalues', ['[[1,3]]', '[[2,4]]', '[[1,1,3]]', '[[1,-9,26,-24]]']),
    ('eigenvectors', ['[[1],[1]]', '[[1],[1]]', '[[1,0],[0,1],[0,0]]', '[[1],[0]]']),
    ('diagonalization', ['[[1,1],[0,1]]', '[[1,1],[1,-1]]', '[[1,0,1],[0,1,1],[0,0,1]]', '1']),
    ('quadratic-form', ['[[2,3],[3,4]]', '[[1,2,0],[2,2,-1],[0,-1,3]]', '[[2,-1],[-1,2]]', '2']),
    ('positive-definite', ['[[2,5]]', '[[1,0,1]]', '[[1,1,0]]', '0']),
])
def test_authored_examples_match_hand_checked_numerical_fixtures(concept, answers):
    for index, answer in enumerate(answers, 1):
        exercise = BY_ID[f'{concept}-{index:02d}']
        assert check_course_answer(exercise['_check'], answer)
        assert diagnose_course(exercise, [exercise['goal'] + ' = ' + answer])['goal_reached']


@pytest.mark.parametrize('exercise', COURSE_EXERCISES, ids=lambda e: e['id'])
def test_every_exercise_accepts_independently_computed_answer_and_rejects_sample(exercise):
    answer = independent_answer(exercise['_check'])
    submitted = notation(answer)
    assert check_course_answer(exercise['_check'], submitted)
    result = diagnose_course(exercise, [f"{exercise['goal']} = {submitted}"])
    assert result['status'] == 'verified'
    assert result['goal_reached'] is True
    assert result['first_issue'] is None
    assert not check_course_answer(exercise['_check'], '[[97,89,83,79,73,71]]')
    sample = diagnose_course(exercise, exercise['sample_steps'])
    assert sample['status'] == 'needs_revision'
    assert sample['goal_reached'] is False
    assert sample['first_issue'] == 0
    assert all('错误教学示例' in step for step in exercise['sample_steps'])


@pytest.mark.parametrize('exercise', COURSE_EXERCISES, ids=lambda e: e['id'])
@pytest.mark.parametrize('seed', [7, 13, 14, 2026])
def test_variants_change_the_actual_data_and_match_independent_math(exercise, seed):
    variant = build_variant(exercise, seed)
    assert variant['kind'] == 'course' and variant['verified_by'] == 'sympy'
    assert variant['exercise_id'] == exercise['id']
    assert variant['concept_id'] == exercise['concept_id']
    assert variant['latex'] != exercise['latex']
    assert variant == build_variant(exercise, seed)
    # The private answer contains the givens as well as the grading rule.
    # Verify those givens really appear on the independent question.
    for name, rows in variant['answer']['matrices'].items():
        assert name + '=' + sp.latex(sp.Matrix(rows)) in variant['latex']
    answer = independent_answer(variant['answer'])
    assert check_course_answer(variant['answer'], notation(answer))
    assert not check_course_answer(variant['answer'], '[[97,89,83,79,73,71]]')
    json.dumps(variant, ensure_ascii=False)


@pytest.mark.parametrize('exercise', COURSE_EXERCISES, ids=lambda e: e['id'])
def test_numerically_wrong_result_of_the_right_shape_is_rejected(exercise):
    spec = exercise['_check']
    correct = independent_answer(spec)
    if spec['mode'] in {'basis', 'diagonalizer', 'nonzero-null', 'eigenvector'}:
        wrong = sp.zeros(*correct.shape)
    elif isinstance(correct, sp.MatrixBase):
        wrong = correct.copy()
        wrong[0] += 1
    else:
        wrong = correct + 1
    assert not check_course_answer(spec, notation(wrong))
    result = diagnose_course(exercise, [exercise['goal'] + ' = ' + notation(wrong)])
    assert result['status'] == 'needs_revision' and not result['goal_reached']


def test_nonzero_homogeneous_and_eigenvectors_allow_scaling_and_reject_zero_or_bad_shape():
    for key in ('homogeneous-systems-01', 'homogeneous-systems-02', 'eigenvectors-01', 'eigenvectors-02', 'eigenvectors-04'):
        spec = BY_ID[key]['_check']
        v = independent_answer(spec)
        assert check_course_answer(spec, notation(-sp.Rational(3, 2) * v))
        assert not check_course_answer(spec, notation(sp.zeros(v.rows, 1)))
        assert not check_course_answer(spec, notation(v.T))
        assert not check_course_answer(spec, notation(sp.zeros(v.rows + 1, 1)))


def test_alternative_bases_must_have_the_same_span_dimension_and_independence():
    for key in ('homogeneous-systems-03', 'linear-independence-04', 'basis-dimension-01',
                'basis-dimension-02', 'eigenvectors-03'):
        spec = BY_ID[key]['_check']
        basis = independent_answer(spec)
        change = sp.eye(basis.cols)
        change[0, 0] = -2
        change[0, 1] = 3
        assert check_course_answer(spec, notation(basis * change))
        assert not check_course_answer(spec, notation(basis[:, :1]))
        dependent = basis.copy()
        dependent[:, 1] = dependent[:, 0]
        assert not check_course_answer(spec, notation(dependent))
        assert not check_course_answer(spec, notation(basis.row_join(basis[:, :1])))
        wrong_space = basis.copy()
        outside = next(v for v in sp.eye(basis.rows).columnspace() if basis.row_join(v).rank() > basis.rank())
        wrong_space[:, 0] = outside
        assert not check_course_answer(spec, notation(wrong_space))


def test_diagonalizers_allow_scaling_permutation_and_mixing_repeated_eigenspaces():
    for key in ('diagonalization-01', 'diagonalization-02', 'diagonalization-03'):
        spec = BY_ID[key]['_check']
        p = independent_answer(spec)
        reordered = sp.Matrix.hstack(*(p[:, j] * (-j - 2) for j in reversed(range(p.cols))))
        assert check_course_answer(spec, notation(reordered))
        assert not check_course_answer(spec, notation(sp.zeros(p.rows)))
        assert not check_course_answer(spec, notation(p[:, :1]))
        assert not check_course_answer(spec, notation(sp.eye(p.rows)))
    spec = BY_ID['diagonalization-03']['_check']
    a = sp.Matrix(spec['matrices']['A'])
    _, _, repeated = next(item for item in a.eigenvects() if len(item[2]) == 2)
    other = next(item[2][0] for item in a.eigenvects() if len(item[2]) == 1)
    assert check_course_answer(spec, notation(sp.Matrix.hstack(repeated[0] + repeated[1], 2 * repeated[1], other)))


def test_repeated_eigenvalues_are_a_multiset_not_a_set():
    spec = BY_ID['eigenvalues-03']['_check']
    spectrum = independent_answer(spec)
    assert check_course_answer(spec, notation(sp.Matrix(list(reversed(list(spectrum))))))
    unique = list(dict.fromkeys(spectrum))
    assert not check_course_answer(spec, notation(sp.Matrix([unique])))
    changed = spectrum.copy()
    changed[0] += 1
    assert not check_course_answer(spec, notation(changed))


def test_defective_repeated_eigenvalue_does_not_imply_diagonalizability():
    exercise = BY_ID['diagonalization-04']
    assert check_course_answer(exercise['_check'], '1')
    assert not check_course_answer(exercise['_check'], '3')
    spec = deepcopy(BY_ID['diagonalization-01']['_check'])
    spec['matrices']['A'] = [[2, 1], [0, 2]]
    for p in ('[[1,0],[0,1]]', '[[1,1],[0,1]]', '[[1,2],[0,0]]'):
        assert not check_course_answer(spec, p)


def test_semidefinite_and_indefinite_boundaries_are_distinguished():
    assert check_course_answer(BY_ID['positive-definite-02']['_check'], '[[1,0,1]]')
    assert not check_course_answer(BY_ID['positive-definite-02']['_check'], '[[2,0,0]]')
    assert not check_course_answer(BY_ID['positive-definite-02']['_check'], '[[1,1,0]]')
    assert check_course_answer(BY_ID['positive-definite-03']['_check'], '[[1,1,0]]')
    assert check_course_answer(BY_ID['positive-definite-04']['_check'], '0')


def test_three_dimensional_positive_flag_covers_zero_pivot_and_strictly_positive_cases():
    exercise = BY_ID['positive-definite-04']
    variants = [build_variant(exercise, seed) for seed in range(40)]
    semidefinite = next(v for v in variants if sp.Matrix(v['answer']['matrices']['A']).det() == 0)
    a = sp.Matrix(semidefinite['answer']['matrices']['A'])
    assert a.is_positive_semidefinite is True
    assert check_course_answer(semidefinite['answer'], '0')
    assert not check_course_answer(semidefinite['answer'], '1')
    positive = next(v for v in variants if sp.Matrix(v['answer']['matrices']['A']).is_positive_definite)
    assert check_course_answer(positive['answer'], '1')
    assert not check_course_answer(positive['answer'], '0')


def test_full_rank_homogeneous_system_has_no_nonzero_solution_or_nonempty_kernel_basis():
    spec = deepcopy(BY_ID['homogeneous-systems-02']['_check'])
    spec['matrices']['A'] = [[1, 0], [0, 1]]
    for vector in ('[[0],[0]]', '[[1],[0]]', '[[0],[1]]'):
        assert not check_course_answer(spec, vector)
    spec = deepcopy(BY_ID['basis-dimension-02']['_check'])
    spec['matrices']['A'] = [[1, 0], [0, 1]]
    assert not check_course_answer(spec, '[[0],[0]]')
    assert not check_course_answer(spec, '[[1,0],[0,1]]')


def test_nonunique_particular_solution_is_checked_against_all_original_equations():
    for key in ('linear-systems-02', 'linear-combination-03'):
        spec = BY_ID[key]['_check']
        a = sp.Matrix(spec['matrices']['A'])
        solution = independent_answer(spec)
        assert check_course_answer(spec, notation(solution + 7 * a.nullspace()[0]))
        wrong = solution.copy()
        wrong[0] += 1
        assert not check_course_answer(spec, notation(wrong))


def test_diagnosis_uses_checkpoints_but_tautologies_do_not_finish_a_problem():
    exercise = BY_ID['determinant-properties-01']
    result = diagnose_course(exercise, ['det(A) = det(A)'])
    assert result['status'] == 'in_progress' and not result['goal_reached']
    determinant = sp.Matrix(exercise['matrices']['A']).det()
    result = diagnose_course(exercise, [f'det(A) = {determinant}', f'd = {determinant}'])
    assert result['status'] == 'verified'
    result = diagnose_course(exercise, [f'd = {determinant} = {determinant + 1}', f'd = {determinant}'])
    assert result['first_issue'] == 0
    assert result['steps'][1]['status'] == 'dependent'
    assert not result['goal_reached']
    result = diagnose_course(exercise, ['显然用老师的定理可以证明', f'd = {determinant}'])
    assert result['status'] == 'uncertain' and not result['goal_reached']


def test_target_assignment_needs_explicit_numeric_result_and_preserves_symbol_definitions():
    exercise = BY_ID['determinant-properties-01']
    assert diagnose_course(exercise, ['d = det(A)'])['status'] == 'in_progress'
    result = diagnose_course(exercise, ['A = [[0,0,0],[0,0,0],[0,0,0]]', 'd = 0'])
    assert result['steps'][0]['status'] == 'incorrect'
    assert result['steps'][1]['status'] == 'dependent'


@pytest.mark.parametrize('submitted', [
    "__import__('os').system('echo unsafe')", 'open("x","w")', '1/0', '9**999999',
    '[1]*1000000', 'A.__class__', 'lambda: 1', '[[float("nan")]]',
    '[[1],[2,3]]', '[[1,2]]**999999', '[[1]]; 1', '[[' + '1,' * 1000 + '1]]',
])
def test_all_graders_reject_unsafe_malformed_or_unbounded_input(submitted):
    for exercise in COURSE_EXERCISES:
        assert not check_course_answer(exercise['_check'], submitted)
        if len(submitted) <= 790:
            result = diagnose_course(exercise, [f"{exercise['goal']} = {submitted}"])
            assert not result['goal_reached']
            assert result['status'] == 'uncertain'


@pytest.mark.parametrize('steps', [[], [''], [' '], ['1'] * 31, ['x' * 801], [None]])
def test_diagnosis_rejects_invalid_step_envelopes(steps):
    with pytest.raises(ValueError):
        diagnose_course(COURSE_EXERCISES[0], steps)


def test_answer_labels_must_match_and_fractions_are_exact():
    spec = BY_ID['orthogonality-02']['_check']
    expected = independent_answer(spec)
    assert check_course_answer(spec, 'p = ' + notation(expected))
    assert not check_course_answer(spec, 'made_up = ' + notation(expected))
    assert not check_course_answer(spec, 'p = p')
    assert not check_course_answer(spec, notation(expected) + '=0')
    simple = {'mode': 'exact', 'target': 'd', 'value': '1/2', 'matrices': {}}
    assert check_course_answer(simple, '0.5')
    assert not check_course_answer(simple, '0.5000000000000001')


def test_public_exercises_hide_all_internal_validation_and_are_detached():
    allowed = {'id', 'title', 'topic', 'concept_id', 'chapter_id', 'kind', 'prompt', 'latex',
               'difficulty', 'minutes', 'matrices', 'goal', 'sample_steps', 'input_help'}
    for exercise in COURSE_EXERCISES:
        poisoned = deepcopy(exercise)
        poisoned['answer'] = 'private answer sentinel'
        poisoned['future_internal_key'] = 'private answer sentinel'
        public = public_exercise(poisoned)
        assert set(public) == allowed
        assert 'private answer sentinel' not in json.dumps(public, ensure_ascii=False)
        public['sample_steps'].append('modified by consumer')
        assert 'modified by consumer' not in exercise['sample_steps']
        hints = get_course_hints(exercise)
        assert len(hints) == len(set(hints)) == 3
        assert all(10 <= len(hint) <= 180 for hint in hints)
        assert all('答案是' not in hint for hint in hints)
