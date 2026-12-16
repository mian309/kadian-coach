"""Unknown lines and all-correct samples must not inflate error localization."""
import json
from pathlib import Path
import subprocess
import sys

import pytest


def test_human_metric_distinguishes_unknown_line_and_wrong_line(tmp_path):
    tool=Path(__file__).resolve().parents[2]/'scripts/evaluate.py'
    if not tool.is_file():
        pytest.skip('tool is only available in a source checkout')
    records=[
        (['det(A)=11'], 0,'needs_revision'),
        (['含糊表述'],0,'needs_revision'),
        (['1+1=2','det(A)=13'],0,'needs_revision'),
        (['det(A)=5'],None,'verified'),
        (['暂时看不懂'],0,'uncertain'),
    ]
    path=tmp_path/'cases.jsonl'
    out=tmp_path/'assessment.json'
    path.write_text(''.join(json.dumps(dict(id=str(i),exercise_id='det-01',steps=steps,
        annotation_confirmed=True,source='synthetic',first_issue=index,expected_status=status))+'\n'
        for i,(steps,index,status) in enumerate(records)),encoding='utf8')
    command=[sys.executable,str(tool),'--dataset',str(path),'--report',str(out)]
    assert subprocess.run(command,capture_output=True).returncode!=0
    subprocess.run([*command,'--allow-synthetic'],capture_output=True,check=True)
    data=json.loads(out.read_text(encoding='utf8'))
    assert data.get('known_errors')==3
    assert data['error_exact']==1 and data['error_within_one']==2
    assert data['uncertain_fraction']==0.4 and data['unearned_passes']==0
    assert data['status_and_line_exact']==3
    assert data['scope']=='synthetic-or-mixed'
