"""Run real HTTPS workflow checks with a temporary account; remove it afterward."""
import json
import argparse
import time
from pathlib import Path
import httpx

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('base', nargs='?', default='https://112.126.95.49/kadian')
parser.add_argument('--require-formula', action='store_true')
args = parser.parse_args()
base = args.base.rstrip('/')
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
        assert fixed['diagnosis']['coach']['process'] == 'result_only'
        ambiguity = call('POST', 'api/sessions', json={'exercise_id':'det-04','steps':['det(A)=4*3+2*0=12']})
        assert ambiguity['diagnosis']['coach']['process'] == 'coincidence'
        followup = 'api/sessions/' + ambiguity['id'] + '/coach'
        for version, reply in enumerate(('14', '10')):
            checked = call('POST', followup, json={'version':version,'revision':0,'reply':reply})
            probe = checked['diagnosis']['coach']['probe']
            assert probe['first_correct'] is False and probe['solved'] == bool(version)
        progress = call('GET', 'api/progress')
        assert progress['learning']['probe_attempted'] == 1 and progress['independent_attempted'] == 0
        date = call('GET', 'api/exam')['today']
        plan = call('POST','api/exam/plan',json={'exam_date':date,'scope':['determinant'],
                                                 'daily_minutes':30,'expected_version':0})['plan']
        for paused in (True, False):
            plan = call('PUT','api/exam/plan/adjustment',json={'paused':paused,
                                                              'expected_version':plan['version']})['plan']
            assert plan['paused'] is paused
        variant = call('POST', route+'/variant', json={})
        assert 'answer' not in variant
        # Confirm the deployed grading path without contacting the optional cloud provider.
        ai = call('GET','api/ai-review')
        assert isinstance(ai.get('available'),bool)
        chat = call('GET', 'api/ai-chat')
        assert chat['available'] == ai['available']
        if chat['available']:
            assert chat['daily_limit'] == 6 and chat['model'] == ai['model']
        # This smoke check does not contact the model or spend a real user's quota.
        refused = client.post('api/ai-chat',json={'question':'如何理解秩？','consent':False})
        assert refused.status_code == 422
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
        folder = Path(__file__).resolve().parents[1] / 'evaluation/formula-ocr'

        def recognize(name, mode, crop=None):
            with (folder / name).open('rb') as image:
                upload = call('POST', 'api/uploads', files={'file': ('fixture.png', image, 'image/png')})
            job = call('POST', 'api/uploads/' + upload['id'] + '/recognize', json={'mode': mode, 'crop': crop})
            deadline = time.monotonic() + 150
            while time.monotonic() < deadline:
                status = call('GET', 'api/jobs/' + job['id'])
                if status['status'] in ('done', 'failed'):
                    break
                time.sleep(2)
            assert status['status'] == 'done', status.get('error')
            answer = status['result']
            assert answer['needs_confirmation'] and answer['text'].strip()
            return answer['text']

        if args.require_formula:
            assert health['providers']['formula_ocr_installed']
            fraction = recognize('images/structure-fractions-clean.png', 'formula', [.05, .05, .95, .95])
            assert fraction == r'\begin{pmatrix}\frac{1}{2}&0\\0&\frac{3}{4}\end{pmatrix}', fraction
            ink = recognize('ink/ink-1.png', 'formula')
            assert ink == '2+3=4', ink
        text = recognize('images/plain-det-clean.png', 'text')
        assert 'det(A)' in text.replace(' ', ''), text
        print(json.dumps({'health':health,'first_issue':1,'revision':'verified','variant_created':True,'assessment_resume_and_self_check':True,
                          'coach_probe_and_pause':True,'chat_available':chat['available'],'cloud_review_available':ai['available'],'ocr_text':text,'formula_checks':args.require_formula},ensure_ascii=False))
    finally:
        call('DELETE','api/account',json={'account_id':auth['user']['id']})
