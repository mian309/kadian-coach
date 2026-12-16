"""Real HTTP, PostgreSQL, Redis and OCR integration on a disposable Compose project."""
import io
import json
import os
from pathlib import Path
import subprocess
import time
import sys

import httpx
from PIL import Image, ImageDraw, ImageFont

project = os.environ.get('COMPOSE_PROJECT_NAME', '')
if not project.startswith('kadian-ci-'):
    raise SystemExit('Use a disposable COMPOSE_PROJECT_NAME starting with kadian-ci-. Never run against production.')
root = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'scripts'))
from evaluate_formula_ocr import matches
(root/'output').mkdir(exist_ok=True)
evidence = {}

def compose(*args):
    result=subprocess.run(['docker','compose',*args],cwd=root,check=True,capture_output=True,text=True,timeout=240)
    return result.stdout.strip()

client=httpx.Client(base_url='http://127.0.0.1:8765/api/',timeout=30,trust_env=False)
def call(method,path,**kwargs):
    response=client.request(method,path,**kwargs)
    response.raise_for_status()
    return response.json()

def wait_job(job_id, *, review_kind=None):
    deadline=time.monotonic()+175
    while time.monotonic()<deadline:
        value=call('GET','jobs/'+job_id)
        if value['status'] in ('done','failed'):
            assert value['status']=='done',value
            result = value['result']
            if review_kind is None:
                assert result['text'].strip() and not result.get('review'), value
            else:
                review = result['review']
                assert review['kind'] == review_kind and review['prompt'].strip(), value
                assert result['needs_confirmation'] and result['preprocessing']['review_only'], value
                assert not any(result[k] for k in ('text', 'raw_text', 'steps', 'alternatives')), value
                assert not result.get('structure'), value
            return value
        time.sleep(2)
    raise AssertionError('OCR task did not finish before its deadline')

try:
    health=call('GET','health')
    assert health['storage']=='postgresql' and health['queue']=='redis',health
    evidence['postgresql_and_redis']=True
    assert compose('exec','-T','redis','redis-cli','PING')=='PONG'
    auth=call('POST','auth/guest',json={'name':'Compose integration fixture'})
    client.headers['Authorization']='Bearer '+auth['token']
    other=call('POST','auth/guest',json={})
    session=call('POST','sessions',json={'exercise_id':'det-01','steps':['det(A)=5']})
    assert session['diagnosis']['status']=='verified'
    assert client.get('sessions/'+session['id'],headers={'Authorization':'Bearer '+other['token']}).status_code==404
    evidence['account_isolation']=True
    # Opt-in history must work across logins even with cloud AI disabled.
    history='ai-chat/history'
    assert client.get(history).status_code==403
    login={'username':'compose_student','password':'compose-test-only'}
    owner=call('POST','auth/register',json=login)['id']
    second={'Authorization':'Bearer '+call('POST','auth/login',json=login)['token']}
    assert call('PUT',history,json=dict(op='enable',revision=0,owner=owner))['enabled']
    chat=dict(id='c'*32,mode='free',draft='矩阵的秩',turns=[])
    change=dict(op='sync',revision=1,owner=owner,save=[chat])
    assert call('PUT',history,json=change)['revision']==2
    assert client.put(history,headers=second,json=change).status_code==409
    assert call('GET',history,headers=second)['entries'][0]['chat']==chat
    # Cloud feedback is opt-in and the OCR worker has no reason to receive the credential.
    assert call('GET','ai-review') == {'available':False}
    compose('exec','-T','worker','python','-c',"import os; assert 'UNIPORT_API_KEY' not in os.environ")
    paper=call('POST','assessments',json={'pack_id':'mock-a'})
    paper_path='assessments/'+paper['id']
    assert 'solution' not in str(paper) and 'expected' not in str(paper)
    assert client.get(paper_path,headers={'Authorization':'Bearer '+other['token']}).status_code==404
    draft={'version':paper['version'],'answers':{'0':{'cells':[['D']]},'6':{'cells':[['3+8']]},
           '17':{'work':'从定义出发，核对第一个条件。'}},'position':17,'flags':[6]}
    saved=call('PUT',paper_path,json=draft)
    assert saved['version']==2 and client.put(paper_path,json=draft).status_code==409
    first=call('POST','visual-study/swap',json={'choice':0,'expected_attempts':0})
    assert not first['is_correct'] and first['first_choice']==0
    assert client.get('visual-study',headers={'Authorization':'Bearer '+other['token']}).json()[0]['result'] is None
    retry=call('POST','visual-study/swap',json={'choice':1,'expected_attempts':1})
    assert retry['is_correct'] and retry['attempts']==2
    assert client.post('visual-study/swap',json={'choice':2,'expected_attempts':1}).status_code==409
    image=Image.new('RGB',(1100,220),'white'); draw=ImageDraw.Draw(image)
    font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',44)
    draw.text((30,65),'det(A) = 2 * 4 - 3 * 1',font=font,fill='black')
    data=io.BytesIO(); image.save(data,format='PNG')
    upload=call('POST','uploads',files={'file':('fixture.png',data.getvalue(),'image/png')})
    # Stop the worker: prove this task is queued in Redis, rather than run in API memory.
    compose('stop','worker')
    job=call('POST','uploads/'+upload['id']+'/recognize',json={'mode':'text'})
    assert call('GET','jobs/'+job['id'])['status']=='queued'
    assert int(compose('exec','-T','redis','redis-cli','LLEN','rq:queue:ocr'))>=1
    # Restart Redis before consumption to exercise AOF queue persistence.
    time.sleep(2)
    compose('restart','redis')
    compose('up','-d','--wait','--wait-timeout','120')
    result=wait_job(job['id'])
    evidence['text_ocr']=result['result']['text']
    evidence['redis_queue_survives_restart']=True
    count=compose('exec','-T','db','psql','-U','coach','-d','coach','-tAc','SELECT count(*) FROM learning_sessions')
    assert int(count)==1,count
    # Recreate containers without -v: account, tokens, rows, files and models must persist.
    compose('down')
    compose('up','-d','--wait','--wait-timeout','180')
    assert call('GET','sessions/'+session['id'])['id']==session['id']
    assert call('GET','jobs/'+job['id'])['status']=='done'
    assert (call('GET','export')['sessions'][0]['id'])==session['id']
    assert call('GET',history,headers=second)['entries'][0]['chat']==chat
    evidence['cross_device_history_after_restart']=True
    assert call('GET','visual-study')[0]['result']==retry
    evidence['visual_progress_private_and_persistent']=True
    resumed=call('POST','assessments',json={'pack_id':'mock-a'})
    assert resumed['id']==paper['id'] and resumed['answers']==saved['answers'] and resumed['flags']==[6]
    graded=call('PUT',paper_path,json={**draft,'version':2,'submit':True})
    report=graded['report']
    assert report['earned']==6 and report['manual']==12 and report['total']==100
    checked=call('PUT',paper_path+'/self-check',json={'version':graded['version'],'checks':[0]})
    assert checked['report']==report and checked['self_checks']==[0]
    assert call('GET','assessments')['history'][0]['earned']==6
    evidence['private_mock_resume_scoring_and_self_check']=True
    again=call('POST','uploads/'+upload['id']+'/recognize',json={'mode':'text'})
    wait_job(again['id'])
    evidence['postgres_files_models_survive_recreate']=True
    compose('stop','worker','redis')
    started=time.monotonic()
    unavailable=call('POST','uploads/'+upload['id']+'/recognize',json={'mode':'text'})
    assert unavailable['status']=='failed' and time.monotonic()-started<20,unavailable
    assert call('GET','sessions/'+session['id'])['id']==session['id']
    compose('up','-d','--wait','--wait-timeout','120')
    recovered=call('POST','uploads/'+upload['id']+'/recognize',json={'mode':'text'})
    wait_job(recovered['id'])
    evidence['redis_outage_fails_clearly_and_recovers']=True
    # Formula OCR uses a separate model cache and the same worker/shared upload path.
    formula=call('POST','uploads/'+upload['id']+'/recognize',json={'mode':'formula'})
    evidence['formula_ocr']=wait_job(formula['id'])['result']['text']
    # Real structural results must survive Redis delivery and PostgreSQL JSON.
    manifest=json.loads((root/'evaluation/formula-ocr/manifest.json').read_text(encoding='utf-8'))
    evidence['structured_formula_jobs']=[]
    for sample_id,method in [('structure-aug4-clean','matrix-cells'),('structure-system3-clean','system-rows'),('plain-det-clean','plain-text'),
                             ('holdout-quadratic-clean','quadratic-sides'),('structure-symbolic-clean','symbolic-matrix'),
                             ('structure-fractions-clean','fraction-matrix'),('structure-two-matrices-clean','matrix-product'),
                             ('structure-rect-tiny','faint-matrix'),('complex-letters-indexed-small','indexed-matrix'),
                             ('complex-letters-case-clean','indexed-matrix'),('complex-fraction-full-small','recursive-fraction-matrix'),
                             ('complex-fraction-nested-clean','recursive-fraction-matrix'),('complex-fraction-power-small','recursive-fraction-matrix'),
                             ('complex-product-plus-small','matrix-operation'),('complex-letters-case-small','tiny-letter-context'),
                             ('complex-letters-other-small','tiny-letter-scales'),('complex-fraction-nested-small','tiny-fraction-matrix'),
                             ('complex-quadratic-negative-small','tiny-polynomial'),('complex-quadratic-short-small','tiny-polynomial'),
                             ('complex-polynomial-cubic-small','tiny-polynomial'),
                             ('complex-letters-ambiguous-clean','source-context-matrix'),('complex-letters-ambiguous-small','source-context-matrix'),
                             ('complex-quadratic-y-tiny','tiny-polynomial'),('complex-polynomial-fraction-small','notation-normalized')]:
        sample=next(row for row in manifest if row['id']==sample_id)
        raw=(root/'evaluation/formula-ocr'/sample['image']).read_bytes()
        sample_upload=call('POST','uploads',files={'file':(sample_id+'.png',raw,'image/png')})
        sample_job=call('POST','uploads/'+sample_upload['id']+'/recognize',json={'mode':'formula'})
        recognized=wait_job(sample_job['id'])['result']
        assert matches(recognized['text'],sample),recognized
        if method=='notation-normalized':
            assert recognized.get('notation_normalized') is True,recognized
        else:
            assert recognized['structure']['method']==method,recognized
        assert recognized['needs_confirmation'] is True,recognized
        if recognized['preprocessing'].get('raw_sequence_truncated'):
            # A capped whole-image prediction is not a selectable alternative.
            # Check the independently verified recovery after Redis and SQL.
            assert sample_id == 'complex-quadratic-negative-small', recognized
            assert recognized['raw_text'] == '' and recognized['alternatives'] == [], recognized
            assert recognized['steps'] == [recognized['text']] and recognized['warnings'], recognized
            assert len(set(recognized['structure']['scales'])) >= 2, recognized
        else:
            assert recognized['raw_text'] and recognized['alternatives'],recognized
        evidence['structured_formula_jobs'].append({'id':sample_id,'text':recognized['text'],'method':method})
    evidence['review_jobs'] = []
    for name, kind in [('four-wide-zero-small', 'lookalikes'), ('four-y-double-tiny', 'double-index'),
                       ('tiny-nested-missing-small', 'missing-denominator')]:
        sample = next(r for r in manifest if r['id'] == name)
        data = (root/'evaluation/formula-ocr'/sample['image']).read_bytes()
        upload = call('POST', 'uploads', files={'file': (name+'.png', data, 'image/png')})
        job = call('POST', 'uploads/'+upload['id']+'/recognize', json={'mode': 'formula'})
        result = wait_job(job['id'], review_kind=kind)['result']
        if kind == 'missing-denominator':
            assert not result['review'].get('candidate')
        else:
            assert matches(result['review']['candidate'], sample)
        evidence['review_jobs'].append(name)
    call('DELETE','account',json={'account_id':auth['user']['id']})
    assert client.get('sessions').status_code==401
    client.headers['Authorization']='Bearer '+other['token']
    call('DELETE','account',json={'account_id':other['user']['id']})
    for table in ['users','tokens','uploads','learning_sessions','jobs','visual_progress','assessment_attempts','review_quotas','chat_shelves','cloud_chats']:
        assert int(compose('exec','-T','db','psql','-U','coach','-d','coach','-tAc',f'SELECT count(*) FROM {table}'))==0,table
    evidence['postgres_account_cascades']=True
    print(json.dumps(evidence,ensure_ascii=False,indent=2))
finally:
    (root/'output/compose-check.log').write_text(json.dumps(evidence,ensure_ascii=False,indent=2),encoding='utf-8')
    client.close()
