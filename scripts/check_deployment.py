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
        print(json.dumps({'health':health,'first_issue':1,'revision':'verified','variant_created':True,'ocr_text':status['result']['text']},ensure_ascii=False))
    finally:
        call('DELETE','api/account',json={'account_id':auth['user']['id']})
