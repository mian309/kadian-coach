from datetime import datetime, timedelta
from types import SimpleNamespace
from coach.practice_selection import choose_practice, task_exercise

DAY=datetime(2026,12,3)
def session(id, exercise, status='verified', offset=0, mode='text'):
    return SimpleNamespace(id=id,exercise_id=exercise,diagnosis={'status':status},input_mode=mode,updated_at=DAY+timedelta(seconds=offset),created_at=DAY+timedelta(seconds=offset))

def test_recent_unresolved_practice_wins_and_sample_is_ignored():
    rows=[session('a','det-01'),session('b','det-02','needs_revision',1),session('c','det-03','needs_revision',3,'sample')]
    selected=choose_practice('determinant',rows)
    assert selected['exercise_id']=='det-02' and '尚未核验' in selected['selection_reason']

def test_latest_attempt_of_same_exercise_can_resolve_older_error():
    rows=[session('old','det-01','needs_revision',1),session('new','det-01','verified',2)]
    selected=choose_practice('determinant',list(reversed(rows)))
    assert selected['exercise_id']!='det-01' and '尚未练过' in selected['selection_reason']

def test_new_student_starts_with_existing_foundation_and_topic_isolation():
    assert choose_practice('eigenvectors',[])['exercise_id']=='eigenvectors-01'
    assert choose_practice('eigenvectors',[session('x','rank-01','needs_revision',9)])['exercise_id']=='eigenvectors-01'

def test_least_practised_after_all_exercises_are_verified():
    rows=[session(str(i),'eigenvectors-'+str(i).zfill(2)) for i in range(1,5)]
    rows.append(session('extra','eigenvectors-01',offset=1))
    assert choose_practice('eigenvectors',rows)['exercise_id']=='eigenvectors-02'

def test_legacy_tasks_keep_original_ids():
    assert task_exercise({'concept_id':'determinant'})=='det-01'
    assert task_exercise({'concept_id':'determinant','exercise_id':'det-02'})=='det-02'

def test_old_hint_update_does_not_resurrect_an_older_error():
    old=session('old','det-01','needs_revision',1)
    old.updated_at=DAY+timedelta(days=1)
    new=session('new','det-01','verified',2)
    assert choose_practice('determinant',[old,new])['exercise_id']!='det-01'
