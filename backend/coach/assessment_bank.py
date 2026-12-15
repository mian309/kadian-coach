"""Stable pack IDs. A started attempt uses its own frozen question snapshot."""

from .assessment_drills import CHALLENGES
from .assessment_papers import PAPER_A, PAPER_B, PAPER_C


def _packs():
    for code, title, level, focus, questions in [
        ('a', '期末 A 卷', '基础应用', '常见题型、规范运算、基础证明', PAPER_A),
        ('b', '期末 B 卷', '综合计算', '参数分类、方程求解、对角化', PAPER_B),
        ('c', '期末 C 卷', '拔高挑战', '结构推理、跨章计算、压轴证明', PAPER_C),
    ]:
        yield {
            'id': 'mock-' + code,
            'mode': 'mock',
            'title': title,
            'level': level,
            'focus': focus,
            'minutes': 120,
            'questions': questions,
        }
    for chapter in CHALLENGES:
        for index, q in enumerate(chapter):
            band = index // 2
            yield {
                'id': f'drill-{q["chapter"]}-{index + 1}',
                'mode': 'drill',
                'title': q['title'],
                'level': ('期末综合', '考研提升', '压轴挑战')[band],
                'focus': q['prompt'],
                'minutes': (9, 14, 20)[band],
                'questions': [q],
            }


PACKS = {pack['id']: pack for pack in _packs()}
