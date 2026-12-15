"""Run real HTTPS workflow checks with a temporary account; remove it afterward."""
import json
import sys
import time
from pathlib import Path
import httpx

base = sys.argv[1] if len(sys.argv) > 1 else 'https://112.126.95.49/kadian'
with httpx.Client(base_url=base + '/', timeout=60, trust_env=False) as client:
    def call(method, path, **kwargs):
        response = client.request(method, path, **kwargs)
        response.raise_for_status()
        return response.json()
    health = call('GET', 'api/health')
    html = client.get('').text
    assert 'name="coach-api-base" content="/kadian"' in html
    auth = call('POST', 'api/auth/guest', json={'name':'部署验收临时账号'})
    client.headers['Authorization'] = 'Bearer ' + auth['token']
    try:
        session = call('POST', 'api/sessions', json={'exercise_id':'det-01','steps':['det(A)=2*4-3*1','det(A)=11']})
        assert session['diagnosis']['first_issue'] == 1
        route = 'api/sessions/' + session['id']
        hint = call('POST', route+'/hints', json={'level':1})
        assert hint['level'] == 1
        fixed = call('POST', route+'/revise', json={'steps':['det(A)=5'],'expected_revision':0})
        assert fixed['diagnosis']['status'] == 'verified'
        variant = call('POST', route+'/variant', json={})
        assert 'answer' not in variant
        # Confirm the deployed grading path without contacting the optional cloud provider.
        ai = call('GET','api/ai-review')
        assert isinstance(ai.get('available'),bool)
        packs = call('GET','api/assessments')['packs']
        assert sum(p['mode']=='mock' for p in packs)==3 and sum(p['mode']=='drill' for p in packs)==36
        attempt = call('POST','api/assessments',json={'pack_id':'mock-a'})
        assert 'expected' not in str(attempt) and 'solution' not in str(attempt)
        path = 'api/assessments/'+attempt['id']
        answers = {'0':{'cells':[['D']]},'6':{'cells':[['22/2']]},'17':{'work':'由正定的定义讨论。'}}
        draft = call('PUT',path,json={'version':attempt['version'],'position':17,'answers':answers,'flags':[6]})
        assert call('GET',path)['flags']==[6]
        result = call('PUT',path,json={'version':draft['version'],'answers':answers,'submit':True})
        report = result['report']
        assert (report['earned'],report['manual'],report['total'])==(6,12,100)
        saved = call('PUT',path+'/self-check',json={'version':result['version'],'checks':[0]})
        assert saved['self_checks']==[0] and saved['report']==report
        fixture = Path(__file__).resolve().parents[1]/'output/ocr-printed-fixture.png'
        with fixture.open('rb') as image:
            upload = call('POST','api/uploads',files={'file':('fixture.png',image,'image/png')})
        job = call('POST','api/uploads/'+upload['id']+'/recognize',json={'mode':'text'})
        deadline = time.monotonic()+150
        while time.monotonic() < deadline:
            status = call('GET','api/jobs/'+job['id'])
            if status['status'] in ('done','failed'): break
            time.sleep(2)
        assert status['status']=='done', status
        assert status['result']['text'].strip(), status
        print(json.dumps({'health':health,'first_issue':1,'revision':'verified','variant_created':True,'assessment_resume_and_self_check':True,
                          'cloud_review_available':ai['available'],'ocr_text':status['result']['text']},ensure_ascii=False))
    finally:
        call('DELETE','api/account',json={'account_id':auth['user']['id']})
