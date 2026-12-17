"""Advisory proof review. References are bound to server-owned text, never to marks."""

import re

INSTRUCTIONS = """
本题为证明题。先独立按原稿还原假设、待证结论和推理链，最后才比对核对要点。要点是一条可行路线，等价论证可同时支撑多个要点，也可绕开某个要点。不得以未采用参考方法为由判错。
当且仅当应核查两个方向。一串可逆等价变形可同时完成两向。反证的临时假设不是错误。核对矛盾是否来自题设，区分逆否与逆命题。对任意向量和存在向量不可互换。消去矩阵须给可逆性或单射等充分条件，讨论非零向量时注意严格正与非负之别。正例通常不能证全称，合法反例可证伪。
按“证明任务”核查。区分缺依据和真的反例，不用示例代替一般证明。只回答首个关键疑问，先解释学生当前思路，再提示怎样沿原思路补充。不要把待定位或 OCR 疑点当成错误。不要以自己的行号代替原稿号。
在上述 JSON 另加 proof 对象。例 "proof":{"method":"direct","focus":"原稿中连续的几个原字","evidence":[{"criterion":1,"line":2,"quote":"该行逐字连续片段"}]}。
method 只用 direct/equivalence/contradiction/contrapositive/induction/cases/counterexample/other。criterion 从核对要点第 1 项起编号。每项至多引用一次，用最能支持它的原稿行。找不到就不填，不伪造引用。不要复制整段原稿。
若引用前文，所用原稿行必须有 evidence 引文。四段文字不写行号或步号，直接说公式和依据。clear 时也要填满四段文字，issue 说明目前未发现的疑点类型。不要把已注明适用条件的标准等价关系或恒等式当作跳步。例如实矩阵下对称性与平方范数恒等式可以直接使用，对所有非零 x 有 Ax≠0、核为零和列线性无关可直接互推。当且仅当可由一条条件完整的等价链一次证完。仅当确有缺失的前提时使用 gap。
step 非零时 focus 必须逐字摘自该行，quote 和 focus 均取 2 至 60 个字符，保留原大小写。step 为 0 时 focus 留空。找不到原文则不下错误结论。"""

METHODS = {
    'direct': '直接证明',
    'equivalence': '等价变形',
    'contradiction': '反证法',
    'contrapositive': '逆否命题',
    'induction': '数学归纳法',
    'cases': '分类讨论',
    'counterexample': '构造反例',
    'other': '按原稿推理',
}


def task(prompt, criteria):
    text = prompt + ' ' + ' '.join(criteria)
    if re.search('当且仅当|充要|双向|逆命题|反向证明|反向排除|⇔', text):
        return '双向论证。分别找出两个方向的依据，或说明为什么每一步都可以反推。'
    if re.search('是否|举反例|证明或否定|判断.*真伪', prompt):
        return '辨析命题。检查例子满足全部前提，并分清证明和证伪。'
    if re.search('上界|下界|等号成立', text):
        return '界与等号。检查每个界的依据，以及合并后能否得到结论。'
    return '从题设到结论。核对量词、关键前提和最后一步是否足以推出结论。'


def _located(steps, n, quote):
    return (
        type(n) is int
        and 1 <= n <= len(steps)
        and isinstance(quote, str)
        and 2 <= len(quote.strip()) <= 60
        and quote.strip() in steps[n - 1]['text']
    )


_REFERENCE = re.compile(r'第\s*([0-9一二三四五六七八九十百]+)\s*[步行]')


def _cn(n):
    digits = '零一二三四五六七八九'
    if n < 10:
        return digits[n]
    return (digits[n // 10] if n >= 20 else '') + '十' + (digits[n % 10] if n % 10 else '')


def references(material, body, number, feedback):
    """Render only independently grounded citations. Never bless a bare number."""
    detail, grounded = evidence(material, body, number)
    allowed = {entry['line'] for entry in detail['criteria'] if entry['line'] is not None}
    if grounded:
        allowed.add(number)
    labels = {token: f'第 {n} 行' for n in allowed for token in (str(n), _cn(n))}
    for text in feedback.values():
        if any(token not in labels for token in _REFERENCE.findall(text)):
            return None
    return {k: _REFERENCE.sub(lambda match: labels[match[1]], text) for k, text in feedback.items()}


def evidence(material, body, number):
    """Ignore invented rows, repeated criterion IDs and arbitrary model prose."""
    steps = material['原稿']
    criteria = material['核对要点']
    proof = body if isinstance(body, dict) else {}
    method = proof.get('method')
    method = METHODS.get(method) if isinstance(method, str) else None
    entries = proof.get('evidence')
    seen = {}
    if isinstance(entries, list) and len(entries) <= 2 * len(criteria):
        for item in entries:
            if not isinstance(item, dict):
                continue
            i, n = item.get('criterion'), item.get('line')
            if type(i) is int and 1 <= i <= len(criteria):
                if i in seen or not _located(steps, n, item.get('quote')):
                    seen[i] = None
                else:
                    seen[i] = n
    ok = _located(steps, number, proof.get('focus'))
    return {
        'task': material['证明任务'],
        'method': method if (ok or any(seen.values())) else None,
        'criteria': [dict(label=label, line=seen.get(i)) for i, label in enumerate(criteria, 1)],
    }, ok
