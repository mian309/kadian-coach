"""Proof anchors and geometry are tied to the current submission."""

import json
import pytest
from coach import cloud_review, proof_analysis, step_analysis
from coach.proof_layout import proof_lines


def _box(x, y, w=180):
    return [[x, y], [x + w, y], [x + w, y + 36], [x, y + 36]]


def test_regions_are_normalized_in_the_original_photo_including_crop_and_join():
    lines = proof_lines(
        ['设A', '为实对称阵', '所以'],
        [0.9] * 3,
        [_box(0, 0), _box(192, 1), _box(0, 100)],
        size=(800, 1200),
        crop=(0.2, 0.25, 0.6, 0.75),
    )
    assert len(lines) == 2
    assert lines[0]['region'] == pytest.approx([0.2, 0.25, 0.386, 0.265417])
    assert lines[1]['region'][1] > 0.28
    assert not any('region' in row for row in proof_lines(['x', 'y'], [1, 1], [[], []], size=(800, 1200)))


def test_page_phrases_preserve_the_source_and_do_not_repair_a_math_error():
    texts = ['正定阵', '实对称阵', '合回于B', '顺房主就式', '归纳假没', 'A不正定', 'x=1+1=3', 'A=O']
    result = proof_lines(texts, [0.88] * 8, size=(1000, 1400))
    assert [r['text'] for r in result[2:5]] == ['合同于B', '顺序主子式', '归纳假设']
    assert [r.get('raw_text', r['text']) for r in result] == texts
    assert all(r['uncertain'] for r in result[2:5])
    assert result[-1]['check_symbols'] and result[-2]['text'] == texts[-2]
    assert proof_lines(texts, [0.99] * 8, size=(600, 430))[2]['text'] == texts[2]
    assert proof_lines(['合回于B'] * 8, [1] * 8, size=(1000, 1400))[0]['text'] == '合回于B'


def _review(monkeypatch, lines, details, step=0, finding='clear', issue='暂未发现矛盾'):
    material = step_analysis.prepare(
        {
            '证明题': True,
            '题目': '证明 P 当且仅当 Q。',
            '已提交的作答': {'work': '\n\n'.join(lines)},
            '核对要点': ['正向', '反向'],
        }
    )

    def complete(settings, payload):
        assert '可逆等价变形' in payload['messages'][0]['content']
        assert '双向论证' in material['证明任务']
        data = dict(
            proof=details,
            step=step,
            finding=finding,
            strength='沿用原稿思路',
            issue=issue,
            explanation='核对条件',
            next_step='检查两个方向',
        )
        return json.dumps({'choices': [{'message': {'content': json.dumps(data)}}]})

    monkeypatch.setattr(cloud_review, '_completion', complete)
    return step_analysis.analyze(('', 'test'), material)


@pytest.mark.parametrize(
    'method,lines',
    [
        ('equivalence', ['P ⇔ R ⇔ Q']),
        ('contrapositive', ['非Q推出非P', '非P推出非Q']),
        ('contradiction', ['假设P且非Q，导出矛盾', '假设Q且非P，导出矛盾']),
        ('direct', ['由P得Q', '由Q得P']),
    ],
)
def test_alternative_proof_can_use_same_line_for_both_directions(monkeypatch, method, lines):
    evidence = [
        dict(criterion=i, line=n, quote=lines[n - 1], score=100) for i, n in enumerate([1, len(lines)], 1)
    ]
    r = _review(monkeypatch, lines, dict(method=method, evidence=evidence))
    a = r['analysis']
    assert a['finding'] == 'clear' and not a['withheld']
    assert a['proof']['method'] == proof_analysis.METHODS[method]
    assert a['proof']['criteria'] == [dict(label='正向', line=1), dict(label='反向', line=len(lines))]
    assert 'score' not in str(r) and 'quote' not in str(r)


@pytest.mark.parametrize(
    'n,q', [(True, '非Q'), (0, '非Q'), (3, '非Q'), (1, '伪造'), (1, '非q'), (1, {}), (1, '')]
)
def test_unknown_evidence_does_not_manufacture_coverage(monkeypatch, n, q):
    proof = dict(
        method='<script>',
        evidence=[
            dict(criterion=1, line=n, quote=q),
            dict(criterion=2, line=1, quote='非Q'),
            dict(criterion=2, line=1, quote='非Q'),
        ],
    )
    r = _review(monkeypatch, ['非Q推出非P'], proof)['analysis']['proof']
    assert not any(v['line'] for v in r['criteria'])
    assert r['method'] is None


@pytest.mark.parametrize(
    'details,why',
    [
        (dict(focus='非P'), '此行假设错误'),
        (dict(focus='由P'), '必须采用标准方法'),
        (dict(focus='由P'), '这一步应扣两分'),
        (dict(focus='由P'), '可能是识别不清'),
        (dict(focus='由P'), '与标准解法不符'),
    ],
)
def test_proof_objection_must_be_grounded(monkeypatch, details, why):
    r = _review(monkeypatch, ['由P得Q'], details, 1, 'error', why)
    assert r['analysis']['withheld'] and r['analysis']['finding'] == 'uncertain'
    assert why not in str(r)


def test_genuine_gap_and_error_remain_distinct(monkeypatch):
    for finding, expected in [('gap', 'gap'), ('error', 'possible')]:
        r = _review(
            monkeypatch, ['设A为矩阵', '由AB=0得B=0'], dict(focus='AB=0'), 2, finding, '还需要 A 的单射条件'
        )
        assert r['analysis']['finding'] == expected and not r['analysis']['withheld']
        assert r['analysis']['step'] == 2


@pytest.mark.parametrize('reference', ['第2步', '第 2 行', '第二步'])
def test_reference_only_accepted_with_an_exact_quote(monkeypatch, reference):
    lines = ['取非零向量', '范数平方非负', '没有说明为何严格为正']
    proof = {'focus': '没有说明', 'evidence': [{'line': 2, 'quote': '范数平方', 'criterion': 1}]}
    issue = reference + '只说明非负。'
    result = _review(monkeypatch, lines, proof, 3, 'gap', issue)
    assert result['feedback']['issue'] == '第 2 行只说明非负。'
    assert not result['analysis']['withheld']
    proof['evidence'][0]['quote'] = '虚构的依据'
    bad = _review(monkeypatch, lines, proof, 3, 'gap', issue)
    assert bad['analysis']['withheld'] and issue not in str(bad)


@pytest.mark.parametrize('reference', ['第0步', '第02步', '第十行', '第42行', '第一百步', '第一行'])
def test_bare_or_invented_step_references_stay_hidden(monkeypatch, reference):
    r = _review(monkeypatch, ['正向', '缺逆向'], {'focus': '缺逆向'}, 2, 'gap', reference + '没写反向')
    assert r['analysis']['withheld'] and r['analysis']['finding'] == 'uncertain'
    assert '没写反向' not in str(r)


def test_objection_separates_supported_premises_and_disputed_claim(monkeypatch):
    lines = ['令 x 非零', '平方范数非负', '所以恒正定', '于是可逆']
    proof = dict(
        method='direct',
        focus='恒正定',
        check='strictness',
        premises=[dict(line=2, quote='范数非负'), dict(line=1, quote='非零')],
        evidence=[dict(criterion=1, line=3, quote='恒正定'), dict(criterion=2, line=4, quote='可逆')],
    )
    result = _review(monkeypatch, lines, proof, 3, 'error', '第2行只说明非负。')
    detail = result['analysis']['proof']
    assert detail['premises'] == [1, 2] and '排除等号' in detail['check']
    assert not any(v['line'] for v in detail['criteria'])
    assert '第 2 行' in result['feedback']['issue']


@pytest.mark.parametrize('line,quote', [(True, '假设'), (1, '假说'), (2, '结论'), (3, '后文'), (0, '假设')])
def test_premise_cannot_point_to_future_or_unquoted_work(monkeypatch, line, quote):
    proof = dict(focus='结论', check='这一步给两分', premises=[dict(line=line, quote=quote)])
    detail = _review(monkeypatch, ['假设成立', '结论成立', '后文补充'], proof, 2, 'gap')['analysis']['proof']
    assert 'check' not in detail and 'premises' not in detail


def test_bad_premise_cannot_authorize_a_line_number(monkeypatch):
    proof = dict(focus='消去', check='cancellation', premises=[dict(line=1, quote='A可逆')])
    r = _review(monkeypatch, ['假设AB=AC', '消去A'], proof, 2, 'error', '第1行已知可逆')
    assert r['analysis']['withheld'] and 'premises' not in r['analysis']['proof']


def test_no_premises_for_clear_or_withheld_reply(monkeypatch):
    proof = dict(focus='', check='direction', premises=[dict(line=1, quote='反设')])
    r = _review(monkeypatch, ['反设结论不成立', '得到矛盾'], proof)['analysis']
    assert 'check' not in r['proof'] and 'premises' not in r['proof']


@pytest.mark.parametrize(
    'issue',
    [
        '当前消息只包含核查规则，没有提供题目 JSON 或证明原稿。',
        '缺少题设与学生推导，无法开始核查。',
        '学生作答为空，请提供原稿文本。',
        '没有收到学生的作答，无法分析。',
    ],
)
def test_rejects_claims_that_nonempty_proof_is_missing(monkeypatch, issue):
    result = _review(monkeypatch, ['由 P 推出 Q', '由 Q 反推 P'], {}, 0, 'continue', issue)
    assert result['analysis']['withheld'] and result['analysis']['step'] == 0
    assert issue not in str(result) and '两个方向' in result['feedback']['next_step']


def test_missing_justification_can_still_be_analyzed(monkeypatch):
    result = _review(
        monkeypatch, ['假设矩阵 A 可逆'], dict(focus='矩阵 A'), 1, 'gap', '没有提供矩阵 A 可逆的理由。'
    )
    assert result['analysis']['finding'] == 'gap' and not result['analysis']['withheld']


def test_gateway_failure_gives_self_check_without_resending(monkeypatch):
    from fastapi import HTTPException

    sent = []

    def unavailable(settings, payload):
        assert isinstance(payload, cloud_review.ProofPayload)
        data = json.loads(payload['messages'][-1]['content'])
        assert next(iter(data)) == '原稿' and data['原稿'][0]['text'] == '平方非负'
        sent.append(data)
        raise HTTPException(502, 'upstream details')

    monkeypatch.setattr(cloud_review, '_completion', unavailable)
    data = step_analysis.prepare(
        {
            '题目': '证明矩阵正定',
            '证明题': True,
            '已提交的作答': {'work': '平方非负'},
            '核对要点': ['严格为正'],
        }
    )
    with pytest.raises(HTTPException) as failure:
        step_analysis.analyze(('', 'test'), data)
    assert len(sent) == 1 and failure.value.status_code == 502
    assert '非零向量' in failure.value.detail and 'upstream' not in failure.value.detail


@pytest.mark.parametrize('proof,seconds', [(False, 24), (True, 45)])
def test_proof_timeout_is_bounded_and_local(monkeypatch, proof, seconds):
    import httpx

    calls = []

    def send(self, request, **kwargs):
        assert json.loads(request.content) == {'model': 'test'}
        assert request.extensions['timeout']['read'] == seconds
        calls.append(1)
        return httpx.Response(200, content=b'test')

    monkeypatch.setattr(httpx.Client, 'send', send)
    data = {'model': 'test'}
    result = cloud_review._completion(('fake', 'test'), cloud_review.ProofPayload(data) if proof else data)
    assert calls == [1] and result == b'test'
