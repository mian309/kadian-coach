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
step 非零时 focus 必须逐字摘自该行，quote 和 focus 均取 2 至 60 个字符，保留原大小写。step 为 0 时 focus 留空。找不到原文则不下错误结论。focus 要能在全文唯一定位，遇到重复的短公式应连同该行的推论一起引用。
若提供“本题复查”，只借它检查推理边界，不能把里面的例子当成学生原稿。用反例时先说清反驳的是哪一步。复查是否已给出额外限制排除反例。区分结论正确但论证不足、题意误读与计算矛盾。
先画出学生实际用到的依赖关系再定位首个疑点。上界和下界、充分性和必要性可以交换顺序。若同一结论后来另有独立证明，应说明早期理由的漏洞有没有影响最终结论，不要笼统判错。边注、夹注可能是补充前提、试算或被否定的猜想，先判断它与哪句相连，不能只按拍照顺序指责循环论证。若取舍影响判断，指出需要核对的原句并用 uncertain。引用重复出现的前提时，连同上下文摘取唯一片段。
对秩的论证，先区分像空间包含和相等、上界与下界。经典伴随矩阵在奇异时满足 AA*=A*A=0，前者约束列，后者约束行。可从行、列、秩标准形、可逆变换等任一路线证明。某个高阶子式非零与所有子式都非零不同。不能从乘积为零直接消去奇异因子。"""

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


def _notation(text):
    text = re.sub(r'\s+', '', text)
    for a, b in (
        (r'\Leftrightarrow', '⇔'),
        (r'\iff', '⇔'),
        ('⟺', '⇔'),
        ('<=>', '⇔'),
        ('当且仅当', '⇔'),
        ('^{T}', 'ᵀ'),
        ('^T', 'ᵀ'),
        (r'^\top', 'ᵀ'),
        (r'^{\top}', 'ᵀ'),
        (r'\neq', '≠'),
        ('!=', '≠'),
        (r'\forall', '∀'),
        (r'\ker', 'ker'),
        ('^{2}', '²'),
        ('^2', '²'),
        (r'\|', '‖'),
        ('||', '‖'),
        (r'\{', '{'),
        (r'\}', '}'),
        ('，', ','),
        ('（', '('),
        ('）', ')'),
    ):
        text = text.replace(a, b)
    return text.rstrip('。.;；')


def guide(material):
    """Examples probe a missing condition, not the student's answer or the score."""
    from . import assessment_drills as drills, assessment_papers as papers

    topics = (
        (
            papers.PAPER_A,
            '非负与正定',
            '非零向量能否落在核里？证明的两个方向各用到了哪个条件？',
            '取 A 为二阶零矩阵。每个向量的平方范数 ‖Ax‖² 都非负，但取 x=(1,0)ᵀ 时它为零。这个例子检验的是从非负跳到正定的推理。',
        ),
        (
            papers.PAPER_B,
            '秩的上下界',
            '非零子式给出哪个界？所有列都落在一维空间里又给出哪个界？也可用可逆变换或秩标准形。',
            '取 A=diag(1,0)。此时 A*=diag(0,1)。虽然 AA*=0，仍有 A*≠0。不能直接消去奇异矩阵。',
        ),
        (
            papers.PAPER_C,
            '对角化与幂',
            '能否从无重根的零化多项式或直和得到对角化？不要预设每个候选特征值都出现。幂公式应对每个正整数成立。',
            '分别代入 A=2I 和 A=−I。它们都满足题设，却各自只有一个特征值。再用 n=1 检验幂公式。',
        ),
        (
            drills.DETERMINANTS,
            '奇偶条件',
            '行列式为零的论证在哪里用了奇数阶？证明 I+A 可逆时有没有不必要地沿用这个条件？',
            '二阶矩阵第一行为 (0,−1)，第二行为 (1,0)。它反对称且行列式为 1，而 I+A 的行列式为 2。',
        ),
        (
            drills.MATRICES,
            '直和与秩',
            '两个像空间之和为全空间能否说明交为零？试用维数或交空间中的向量检查逆向。',
            '取 A=2I。两个像都是全空间，和仍是全空间，交也等于全空间。仅写出向量分解还不能说明唯一性。',
        ),
        (
            drills.SYSTEMS,
            '解集与维数',
            '两个差是否属于齐次解空间、彼此无关并且张成它？非齐次通解还要从哪里出发？',
            '若 Au=Av=b≠0，则 A(v−u)=0。令所有自由系数为零，检查写出的通解是否仍能得到 b。',
        ),
        (
            drills.VECTORS,
            '内积与符号',
            '线性关系中的非零系数能否同号？分组后两边向量的内积，分别由相等和夹角得到什么约束？',
            '三个长度相同的平面向量两两夹角为 120°。任取两个无关，三个却可以相加为零。注意结论只取 n−1 个。',
        ),
        (
            drills.EIGEN,
            '重特征值',
            'A 的特征空间在 B 的作用下是否不变？在其中选基时，如何同时保证正交性和特征向量条件？',
            '取 A=I、B=diag(1,2)。向量 (1,1)ᵀ 是 A 的特征向量，却不是 B 的特征向量。需要说明如何选基。',
        ),
        (
            drills.QUADRATIC,
            '分块与退化情形',
            '正定要求对所有非零分块向量成立。配方时 y=0 是否覆盖？也可核对可逆合同变换的两个方向。',
            '取 A=B=C=[1]。两个对角块都正定，分块向量 (1,−1)ᵀ 却使整个二次型取零。仅检查对角块不够。',
        ),
    )
    for questions, title, review, example in topics:
        if material['题目'] == questions[-1]['prompt']:
            return dict(title=title, review=review, example=example)


def _two_directions(lines, material, sym, a, x, universal):
    """A sufficient two-direction proof with explicit strictness and quantifier."""
    nonzero = rf'{universal}(?:非零(?:向量)?{x}|{x}≠0),?(?:均有|都有|有|均)?'
    independent = rf'{a}的列(?:向量)?线性无关'
    positive = a + 'ᵀ' + a + '正定'
    hence = r',?(?:于是|故|所以|因此|则),?'
    forward = rf'若{independent},则{nonzero}{a}{x}≠0{hence}{positive}'
    back = rf'若{positive},则{nonzero}‖{a}{x}‖²>0{hence}{a}{x}≠0{hence}{independent}'
    for i, j in ((2, 3), (3, 2)):
        if re.fullmatch(forward, lines[i]) and re.fullmatch(back, lines[j]):

            def locate(label):
                if '对称' in label:
                    return sym + 1
                if re.search('长度|范数', label):
                    return 2 - sym
                if '反向' in label:
                    return j + 1
                if '列无关' in label:
                    return i + 1

            return dict(
                local_directions=True,
                method='双向直接证明',
                task=material['证明任务'],
                criteria=[dict(label=v, line=locate(v)) for v in material['核对要点']],
            )


def invalid_generalization(prose):
    """Abstain from common unconditional converse claims in generated feedback."""
    return bool(
        re.search(
            r'零化多项式的(?:每一?个|全部|所有)根都(?:一定|必然|必须)?是(?:矩阵|A)?的?特征值'
            r'|(?:只要|两个矩阵)(?:有|具有)?相同的?特征多项式就(?:必然|一定|必定)?相似'
            r'|实对称矩阵(?:就)?一定正定',
            re.sub(r'[\s,，]', '', prose),
        )
    )


def new_numeric_example(material, prose):
    """Check the provenance of explicit numeric tuples, not their validity."""

    def notation(text):
        return _notation(text).replace('−', '-')

    original = '\n'.join(notation(s) for s in [material['题目'], *(r['text'] for r in material['原稿'])])
    value = r'[+-]?\d+(?:\.\d+)?(?:/\d+)?'
    for item in re.finditer(rf'[\[(]{value}(?:[,;；]{value})+[\])]', notation(prose)):
        if item[0] not in original:
            return True
    return False


def gram_strictness(material):
    """Only diagnose an unconditional jump from a squared norm to positivity.

    Additional hypotheses, quantifier changes, quotations and retractions
    need human review. Do not infer anything from a substring of a line.
    """
    from .assessment_papers import PAPER_A

    question = PAPER_A[-1]
    rows = material['原稿']
    if (
        material['题目'] != question['prompt']
        or len(rows) not in (2, 3)
        or material['核对要点'] != [c['label'] for c in question['criteria']]
    ):
        return
    lines = [_notation(row['text']).replace('>=', '≥').replace(r'\geq', '≥') for row in rows]
    quantifier = r'(?:任取|对任意|对任一|对每个|对于任意|∀)非零(?:向量)?([a-z])'
    given = None
    if len(rows) == 3:
        symmetry = re.fullmatch(
            rf'(?:因|因为|由)?AᵀA(?:是|为)?实?对称(?:矩阵|阵)?(?:,{quantifier})?',
            lines[0],
        )
        if not symmetry:
            return
        given = symmetry[1]
    identity = re.fullmatch(rf'(?:{quantifier},)?([a-z])ᵀAᵀA\2=(?:\(A\2\)ᵀ\(A\2\)=)?‖A\2‖²≥0', lines[-2])
    if not identity or any(v and v != identity[2] for v in (given, identity[1])):
        return
    if not re.fullmatch(
        r'(?:(?:因此|可见|所以|故|于是),?)?(?:(?:不论|无论)A的列(?:向量)?是否线性无关,)?'
        r'AᵀA(?:一定|必然|必|恒|都|总是)?(?:是|为)?正定(?:矩阵|阵)?',
        lines[-1],
    ):
        return
    positions = [1 if len(rows) == 3 else None, len(rows) - 1, None, None]
    return {
        'local_strictness': True,
        'task': material['证明任务'],
        'focus': rows[-1]['text'],
        'premises': [len(rows) - 1],
        'check': CHECKS['strictness'],
        'criteria': [dict(label=v, line=n) for v, n in zip(material['核对要点'], positions, strict=True)],
    }


def gram_chain(material):
    """Recognize a sufficient real Gram argument, not arbitrary proof validity.

    Use complete statements and the same variables throughout. Extra assertions,
    one-way arrows, a single example and weak inequalities all abstain.
    """
    question = _notation(material['题目'])
    target = re.fullmatch(
        r'设([A-Z])(?:是|为)(?:[a-z0-9]+[×*][a-z0-9]+)?实矩阵[。,.]证明\1ᵀ\1正定⇔\1的列(?:向量)?线性无关',
        question,
    )
    if not target or len(material['原稿']) not in (3, 4):
        return
    a = target[1]
    gram = a + 'ᵀ' + a
    lines = [_notation(row['text']) for row in material['原稿']]
    symmetric = rf'(?:\({gram}\)ᵀ={gram}(?:,(?:故|所以|因此)?(?:{gram})?(?:是|为)?实?对称(?:矩阵|阵)?)?|{gram}(?:显然)?(?:是|为)?实?对称(?:矩阵|阵)?)'
    sym = next((i for i in (0, 1) if re.fullmatch(symmetric, lines[i])), None)
    if sym is None:
        return
    universal = r'(?:任取|对任意|对任一|对每个|对于任意|∀)'
    identity = re.fullmatch(
        rf'(?:{universal}(?:非零)?(?:向量)?([a-z]),)?([a-z])ᵀ{gram}\2=(?:\({a}\2\)ᵀ\({a}\2\)=)?‖{a}\2‖²(?:≥0)?',
        lines[1 - sym],
    )
    if not identity or identity[1] and identity[1] != identity[2]:
        return
    x = identity[2]
    if len(lines) == 4:
        return _two_directions(lines, material, sym, a, x, universal)
    # Each link is reversible over the reals: norm zero iff the image is
    # zero; trivial kernel iff the columns are independent.
    chain = re.sub('^(?:所以|因此|故|于是),?', '', lines[2]).split('⇔')
    if not 3 <= len(chain) <= 5 or len(set(chain)) != len(chain):
        return
    if {chain[0], chain[-1]} not in (
        {gram + '正定', a + '的列线性无关'},
        {gram + '正定', a + '的列向量线性无关'},
    ):
        return
    valid = False
    for term in chain[1:-1]:
        if term == 'ker' + a + '={0}':
            continue
        if not re.fullmatch(
            rf'{universal}(?:非零(?:向量)?{x}|{x}≠0),?(?:均有|都有|有|均)?(?:{a}{x}≠0|‖{a}{x}‖²>0|{x}ᵀ{gram}{x}>0)',
            term,
        ):
            return
        valid |= term.endswith(a + x + '≠0') or term.endswith('‖²>0')
    if not valid or not any(t.endswith(a + x + '≠0') or t == 'ker' + a + '={0}' for t in chain):
        return

    def line_for(label):
        if '对称' in label:
            return 1 + sym
        if re.search('长度|范数', label):
            return 2 - sym
        if re.search('列无关|零空间|非零|线性无关', label):
            return 3

    return {
        'local_chain': True,
        'method': '等价变形',
        'task': material['证明任务'],
        'criteria': [dict(label=v, line=line_for(v)) for v in material['核对要点']],
    }


def adjugate_bounds(material):
    """A sufficient trace for the classical adjugate problem only.

    Each nonempty row must establish a complete fact. A kernel dimension is
    required before the image bound. The independent minor may come first.
    """
    from .assessment_papers import PAPER_B

    question = PAPER_B[-1]
    if (
        material['题目'] != question['prompt']
        or len(material['原稿']) != 4
        or material['核对要点'] != [c['label'] for c in question['criteria']]
    ):
        return
    rules = {
        'kernel': (
            r'(?:由|因为)?(?:r\(A\)=n-1|A的秩为n-1)(?:及秩零度定理)?,?'
            r'(?:由秩零度定理|故|所以|得|可知)?(?:dim(?:kerA|\(kerA\))=|A的零空间维数为)(?:n-\(n-1\)=)?1'
        ),
        'upper': (
            r'(?:又|因|因为|由)?det(?:A|\(A\))=0,(?:故|所以|可得)?AA\*=0,'
            r'(?:于是|故|所以)?A\*的?(?:每一列|每列|各列)(?:均|都)?(?:属于|在|落在)'
            r'(?:kerA|A的零空间)(?:中|里)?,(?:故|所以|从而|于是)?r\(A\*\)≤1'
        ),
        'lower': (
            r'(?:又|由|因为)?(?:r\(A\)=n-1,?(?:故|得)?)?A(?:有|存在)'
            r'(?:一个|某个)?(?:非零的?(?:n-1|\(n-1\))阶子式|(?:n-1|\(n-1\))阶子式非零),'
            r'(?:相应|对应)的?代数余子式非零,(?:故|所以)?A\*(?:至少有一个非零(?:元|元素)|非零|≠0),'
            r'(?:故|所以|从而)?r\(A\*\)≥1'
        ),
        'finish': r'(?:综上|因此|所以|故|合并两界|结合两界|综合上下界)?,?(?:可?得)?r\(A\*\)=1',
    }
    places = {}
    for n, row in enumerate(material['原稿'], 1):
        s = _notation(row['text']).replace('−', '-').replace('∗', '*')
        for old, new in (
            (r'\leq', '≤'),
            (r'\geq', '≥'),
            ('<=', '≤'),
            ('>=', '≥'),
            (r'\det', 'det'),
            (r'\dim', 'dim'),
            ('^{*}', '*'),
            ('^*', '*'),
        ):
            s = s.replace(old, new)
        key = next((k for k, pattern in rules.items() if re.fullmatch(pattern, s)), None)
        if not key or key in places:
            return
        places[key] = n
    if places['kernel'] >= places['upper'] or places['finish'] != 4:
        return
    return dict(
        local_bounds=True,
        kernel_line=places['kernel'],
        method='分别证明秩的上下界',
        task=material['证明任务'],
        criteria=[
            dict(label=label, line=places[key])
            for label, key in zip(material['核对要点'], ('lower', 'lower', 'upper', 'finish'), strict=True)
        ],
    )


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
        if sum(s['text'].count(quote.strip()) for s in steps[: number - 1]) != 1:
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
        focus = proof['focus'].strip()
        # Highlight only a unique slice of the server-owned line. A repeated
        # hypothesis in two rows cannot locate the first questionable inference.
        if sum(row['text'].count(focus) for row in steps) != 1:
            return detail, False
        text = steps[number - 1]['text']
        start = text.index(focus)
        detail['focus'] = text[start : start + len(focus)]
        earlier = _premises(steps, proof, number)
        if earlier:
            detail['premises'] = earlier
        check = proof.get('check')
        if isinstance(check, str) and check in CHECKS:
            detail['check'] = CHECKS[check]
    return detail, ok
