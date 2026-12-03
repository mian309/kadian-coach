"""Private, read-only view of the latest answer to each submitted question."""
from copy import deepcopy
from datetime import datetime, timezone
from hashlib import sha256
import json
from .course_catalog import TOPICS
from .practice_selection import choose_practice

WEIGHTS = {'confident_error':4,'needs_review':3,'fragile_correct':2}


def fingerprint(question):
    identity = [question['id'], question['prompt'], question['options']]
    return sha256(json.dumps(identity, ensure_ascii=False, separators=(',',':')).encode()).hexdigest()[:24]


def stamp(value):
    return value.isoformat(timespec='microseconds') + 'Z'


def answered_after(variant, cutoff):
    if not variant.first_correct or not variant.submissions: return False
    first = variant.submissions[0]
    if not first.get('correct') or not first.get('at'): return False
    value = datetime.fromisoformat(first['at'].replace('Z','+00:00'))
    if value.tzinfo: value = value.astimezone(timezone.utc).replace(tzinfo=None)
    return value > cutoff


def build_remediation(attempts, sessions, variants):
    latest, occurrences = {}, {}
    completed = [a for a in attempts if a.report is not None]
    for attempt in sorted(completed, key=lambda a:(a.updated_at,a.created_at,a.id), reverse=True):
        for question in attempt.report['items']:
            key = fingerprint(question)
            occurrences[key] = occurrences.get(key,0)+1
            latest.setdefault(key,(attempt,question))
    counts = {key:0 for key in WEIGHTS}
    items, reviewed = [], 0
    for key,(attempt,q) in latest.items():
        correct = q['choice'] == q['correct']
        if correct and q['confidence']=='sure':
            reviewed += 1
            continue
        signal = 'fragile_correct' if correct else 'confident_error' if q['confidence']=='sure' else 'needs_review'
        counts[signal] += 1
        items.append({'key':key,'attempt_id':attempt.id,'form':attempt.form,'concept_id':q['concept_id'],
            'chapter_id':TOPICS[q['concept_id']]['chapter_id'], 'signal':signal,'updated_at':stamp(attempt.updated_at),
            'occurrences':occurrences[key],'question':{name:deepcopy(q[name]) for name in
                ('id','prompt','options','choice','confidence','correct','explanation')}})
    items.sort(key=lambda item:(-WEIGHTS[item['signal']],-datetime.fromisoformat(item['updated_at'].replace('Z','+00:00')).timestamp(),item['key']))
    real = [s for s in sessions if s.input_mode!='sample']
    real_ids = {s.id for s in real}
    topics = []
    for concept in dict.fromkeys(item['concept_id'] for item in items):
        rows = [item for item in items if item['concept_id']==concept]
        last_seen = max(datetime.fromisoformat(item['updated_at'][:-1]) for item in rows)
        later = [v for v in variants if v.session_id in real_ids and v.payload['concept_id']==concept and answered_after(v,last_seen)]
        topics.append({'id':concept,'title':TOPICS[concept]['title'],'chapter_id':TOPICS[concept]['chapter_id'],
            'count':len(rows),'priority':sum(WEIGHTS[item['signal']] for item in rows),
            'prerequisites':TOPICS[concept]['prerequisites'],'last_seen':stamp(last_seen),
            'independent_after':sum(not v.is_retest for v in later),'retest_after':sum(v.is_retest for v in later),
            **choose_practice(concept,real)})
    topics.sort(key=lambda t:(-t['priority'],list(TOPICS).index(t['id'])))
    return {'items':items,'topics':topics,'counts':counts,'reviewed_count':reviewed,
            'total_questions':len(latest),'attempt_count':len(completed)}
