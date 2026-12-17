"""Advisory proof review. References are bound to server-owned text, never to marks."""

import re

INSTRUCTIONS = """
本题为证明题。学生的完整作答在用户 JSON 顶层“原稿”数组中，读取每个 text 和对应 number。“已提交的作答”只含额外输入框，可以为空，以“原稿”为准。先独立按原稿还原假设、待证结论和推理链，最后才比对核对要点。要点是一条可行路线，等价论证可同时支撑多个要点，也可绕开某个要点。不得以未采用参考方法为由判错。
当且仅当应核查两个方向。一串可逆等价变形可同时完成两向。反证的临时假设不是错误。核对矛盾是否来自题设，区分逆否与逆命题。对任意向量和存在向量不可互换。消去矩阵须给可逆性或单射等充分条件，讨论非零向量时注意严格正与非负之别。正例通常不能证全称，合法反例可证伪。
按“证明任务”核查。区分缺依据和真的反例，不用示例代替一般证明。只回答首个关键疑问，先解释学生当前思路，再提示怎样沿原思路补充。不要把待定位或 OCR 疑点当成错误。不要以自己的行号代替原稿号。
在上述 JSON 另加 proof 对象。例 "proof":{"method":"direct","focus":"原稿中连续的几个原字","check":"quantifier","premises":[{"line":1,"quote":"前一行原文"}],"evidence":[{"criterion":1,"line":2,"quote":"该行逐字连续片段"}]}。
method 只用 direct/equivalence/contradiction/contrapositive/induction/cases/counterexample/other。criterion 从核对要点第 1 项起编号。每项至多引用一次，用最能支持它的原稿行。找不到就不填，不伪造引用。不要复制整段原稿。
若引用前文，所用原稿行必须有 evidence 或 premises 引文。四段文字不写行号或步号，直接说公式和依据。clear 时也要填满四段文字，issue 说明目前未发现的疑点类型。不要把已注明适用条件的标准等价关系或恒等式当作跳步。例如实矩阵下对称性与平方范数恒等式可以直接使用，对所有非零 x 有 Ax≠0、核为零和列线性无关可直接互推。当且仅当可由一条条件完整的等价链一次证完。仅当确有缺失的前提时使用 gap。
额外检查从依据到结论的那一跳。先尝试找出令原推理失败的最小反例，并核对它满足题设。若找不到，重新考虑是否只是缺少解释。反证中暂设待证结论的否定、归纳法中使用较小规模的命题都不算循环论证。正定性论证中要先看前文是否已说明核为零。引用公理、已证定理、不同基下的同一命题时，核查适用条件，不要求重复证明。
有疑点时在 proof 内另附 premises 数组，至多三项，每项为 {"line":1,"quote":"依赖的原句片段"}。只引用严格早于 step 的行，找不到填 []。绝不把有疑点的步骤或依赖它的后续结论当作已证要点。以 evidence 或 premises 定位前文。explanation 具体说清已知什么、还缺什么、为什么不能推出，next_step 给一个就地自查问题。避免泄露完整标准答案。
只在相关时附 proof.check。可选 direction(逆推)、quantifier(量词)、strictness(正定严格性)、cancellation(消去)、contradiction(矛盾)、counterexample(反例)、induction(归纳)、cases(分类)、circular(循环论证)、dimension(维数)。无疑点、识别不清或不适用时省略。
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


CHECKS = {
    'direction': '逆向推理的每个条件也满足吗？',
    'quantifier': '这里需要对所有向量成立，还是找到一个就够了？',
    'strictness': '什么条件能排除等号成立？试把向量取在核里。',
    'cancellation': '消去左因子需要单射，消去右因子需要满射。此处能保证吗？',
    'contradiction': '临时假设与哪条已知条件发生了矛盾？',
    'counterexample': '例子满足所有前提，并且确实否定了结论吗？',
    'induction': '起点、归纳假设和从 k 到 k+1 的推导都覆盖了吗？',
    'cases': '分类是否覆盖了边界和退化情况？',
    'circular': '这一步是否把待证结论当作了前提？',
    'dimension': '乘积的行列数与所用空间的维数是否相容？',
}


def missing_submission(prose):
    """Detect claims of absent input, not a missing mathematical premise."""
    return bool(
        re.search(
            r'(?:没有|未|尚未|无法)(?:提供|收到|给出|看到|读取|获取).{0,16}(?:题目\s*JSON|题目与原稿|学生原稿|证明原稿|学生作答|学生推导|学生的作答|解题过程)'
            r'|(?:题目|题设|题干).{0,8}(?:原稿|学生推导|作答).{0,4}(?:为空|缺失|未提供)'
            r'|(?:只|仅)(?:有|包含|收到).{0,6}(?:核查规则|系统指令|核对规则)'
            r'|(?:请提供|未提供|缺少)(?:完整的?)?(?:题设与学生推导|题目和原稿|题目和作答|学生证明|原稿文本)'
            r'|(?:学生作答|学生原稿|原稿|作答)(?:内容)?(?:为空|未收到|未提供|是空的)',
            prose,
            re.I,
        )
    )


def self_check(material):
    prompt = material['题目']
    if '正定' in prompt:
        return '先检查对称性，再核对是否对每个非零向量都严格为正。哪条前提排除了取零的情况？'
    if re.search('当且仅当|充要|⇔', prompt):
        return '分别写出两个方向的前提和结论。若用等价链，检查每一步能否反推。'
    if '线性无关' in prompt:
        return '从线性组合为零开始，核对哪些条件迫使所有系数同时为零。'
    return material['证明任务']


def _premises(steps, proof, number):
    """Require exact, unambiguous excerpts of earlier lines, never future support."""
    items = proof.get('premises', [])
    if not number or not isinstance(items, list) or len(items) > 3:
        return []
    rows = set()
    for item in items:
        if not isinstance(item, dict):
            return []
        n = item.get('line')
        quote = item.get('quote')
        if not _located(steps, n, quote) or n >= number or n in rows:
            return []
        rows.add(n)
    return sorted(rows)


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
        allowed.update(detail.get('premises', []))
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
    detail = {
        'task': material['证明任务'],
        'method': method if (ok or any(seen.values())) else None,
        'criteria': [dict(label=label, line=seen.get(i)) for i, label in enumerate(criteria, 1)],
    }
    if ok:
        earlier = _premises(steps, proof, number)
        if earlier:
            detail['premises'] = earlier
        check = proof.get('check')
        if isinstance(check, str) and check in CHECKS:
            detail['check'] = CHECKS[check]
    return detail, ok
