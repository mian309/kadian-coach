"""Read sparse handwritten structures from independent layout and glyph evidence.

Only produces a review. No access to the exercise, reference solution or labels.
"""

import re

import cv2
import numpy as np
from PIL import ImageOps

from .chalk_reading import chalk, coordinates, dusty_fraction
from .detached_ink import detached, loop_function, nested_index, short_board
from .formula_handwriting import _read_views, _suggest
from .formula_pen import _delimiter, _equal_marks, _mid, _piece
from .formula_structure import tight_crop
from .ink_joined import _slants, _vote
from .nested_ink import nested_marks
from .pen_expressions import _union
from .pen_strokes import board_arithmetic, pen_marks, small_power
from .ruled_ink import joined_coordinate, ruled, separated_coordinate


def _options(values, prompt):
    return dict(kind='handwriting', prompt=prompt, choices=list(dict.fromkeys(values)))


def _stack(top, bottom, env='pmatrix'):
    return r'\begin{' + env + '}' + top + r'\\ ' + bottom + r'\end{' + env + '}'


def _bar(b):
    return b[2] >= 2.25 * b[3]


def _cross(mask, b):
    x, y, w, h = b
    patch = mask[y : y + h, x : x + w]
    return w > 0.28 * h and np.max(patch.sum(axis=0)) > 0.36 * h and np.max(patch.sum(axis=1)) > 0.38 * w


def _floor(mask, b, side):
    x, y, w, h = b
    part = mask[y : y + h, x : x + w]
    foot = part[-max(1, h // 6) :]
    stem = part[: h // 2]
    base = np.nonzero(foot)[1]
    line = np.nonzero(stem)[1]
    if not base.size or not line.size:
        return False
    # The bounding box may overlap the neighbouring digit. A foot extends
    # inwards beyond the stem at the very bottom, with no matching top cap.
    anchor = np.median(np.nonzero(part[h * 2 // 3 : h * 5 // 6])[1])
    end = np.max(base) if side > 0 else np.min(base)
    top = part[: max(1, h // 10)].sum(axis=1)
    return np.ptp(base) > 0.65 * w and (end - anchor) * side > 0.42 * w and top.max() < 0.56 * w


class _Ink:
    def __init__(self, core, boxes, reader):
        self.core = core
        self.boxes = boxes
        self.mask = np.asarray(core) < 118
        self.reader = reader
        # Cache only for this crop, never across requests.
        self.cache = {}

    def words(self, *ids):
        if ids not in self.cache:
            self.cache[ids] = self._words(*ids)
        return self.cache[ids]

    def _words(self, *ids):
        piece = _piece(self.core, _union([self.boxes[k] for k in ids])) if ids else self.core
        return [s for s, _ in _read_views(piece, self.reader, minimum=0.42)]

    def read(self, *ids):
        return _vote(self.words(*ids), 3) or ''

    def lean(self, *ids, angles=(-18, -10, 0, 10, 18)):
        return _slants(self.core, _union([self.boxes[i] for i in ids]), angles, self.reader)

    def symbol(self, *ids):
        value = self.read(*ids)
        if re.fullmatch('[a-zA-Z0-9]', value):
            return value

    def square(self):
        # Four distinct cells, with a signed product confined to the lower left.
        b = self.boxes
        if (
            len(b) != 8
            or _delimiter(self.mask, b[0], 1) != 'bmatrix'
            or _delimiter(self.mask, b[-1], -1) != 'bmatrix'
        ):
            return
        mid = self.core.height * 0.39
        top = [i for i in range(1, 7) if b[i][1] + b[i][3] < mid]
        bot = [i for i in range(1, 7) if b[i][1] > mid]
        if len(top) != 2 or len(bot) != 4:
            return
        minus, first, last, right = bot
        if not (
            _bar(b[minus])
            and b[first][1] < _mid(b[minus])[1] < b[first][1] + b[first][3]
            and b[minus][0] + b[minus][2] < b[first][0]
            and b[last][0] + b[last][2] < b[right][0]
            and 0.45 < b[first][3] / b[last][3] < 0.82
            and b[minus][0] < _mid(b[top[0]])[0] < b[last][0] + b[last][2]
            and abs(_mid(b[top[1]])[0] - _mid(b[right])[0]) < 0.4 * b[right][3]
        ):
            return
        digits = self.read(*top)
        final = self.symbol(right)
        product = self.read(minus, first, last)
        if not (
            re.fullmatch('[0-9]{2}', digits)
            and final
            and final.isdigit()
            and re.fullmatch('-[A-Za-z]{2}', product)
            and self.symbol(first) == product[1]
            and self.symbol(last) == product[2]
        ):
            return
        tilted = _vote(self.lean(minus, first, last, angles=(12, 18, 24)))
        if tilted != '-' + product[1].lower() + product[2]:
            return
        return _suggest(
            _stack('&'.join(digits), tilted + '&' + final, 'bmatrix'),
            '四个格子已分开读。请确认左下格的负号、字母大小写和右上格的数字。',
        )

    def column(self):
        b = self.boxes
        h = self.core.height
        if _delimiter(self.mask, b[-1], -1) != 'pmatrix' or b[-1][3] < 0.76 * h:
            return
        starts = [
            i for i, v in enumerate(b[:-2]) if v[3] > 0.50 * h and _delimiter(self.mask, v, 1) == 'pmatrix'
        ]
        if not starts:
            if b[0][3] < 0.72 * h or self.lean(0).count('(') < 3:
                return
            starts = [0]
        k = starts[0]
        cells = list(range(k + 1, len(b) - 1))
        if any(not _mid(b[k])[0] < _mid(b[i])[0] < _mid(b[-1])[0] for i in cells):
            return
        top = [i for i in cells if _mid(b[i])[1] < h * 0.50]
        low = [i for i in cells if i not in top]
        if not top or not low or max(b[i][1] + b[i][3] for i in top) >= min(b[i][1] for i in low):
            return
        if k == 0 and len(top) == 3 and len(low) == 1:
            expr = self.read(*top)
            if (
                re.fullmatch(r'\[[a-zA-Z]\]', expr)
                and self.symbol(*low)
                and min(b[top[i]][3] for i in (0, 2)) > 1.4 * b[top[1]][3]
                and _vote(self.lean(*top), 3) == expr
            ):
                return _suggest(_stack(expr, self.symbol(*low)), '请核对上行的方括号和下行数字。')
        if k == 0 and all(3 <= len(row) <= 4 for row in (top, low)):
            terms = []
            for row in (top, low):
                var = self.symbol(*row[:-2])
                sign, last = row[-2:]
                expr = self.read(*row)
                if not (
                    var
                    and var.isalpha()
                    and _bar(b[sign])
                    and b[last][1] < _mid(b[sign])[1] < b[last][1] + b[last][3]
                    and re.fullmatch(var + r'-\d', expr)
                    and _vote(self.lean(*row), 3) == expr
                ):
                    return
                terms.append(expr)
            return _suggest(_stack(*terms), '请逐行核对变量、减号和数字。')
        if k == 0 and len(top) == 4 and len(low) == 1:
            plus, minus, root, inside = map(b.__getitem__, top)
            # A radical needs a vinculum above the radicand and a hook to its left.
            x, y, w, r = root
            over = self.mask[y : y + r // 3, x : x + w]
            if not (
                _bar(minus)
                and _cross(self.mask, plus)
                and minus[1] > plus[1] + plus[3]
                and abs(_mid(plus)[0] - _mid(minus)[0]) < 0.4 * plus[2]
                and x > minus[0] + minus[2]
                and inside[0] > x + 0.22 * w
                and inside[0] + inside[2] <= x + w
                and inside[1] > y + 0.3 * r
                and np.count_nonzero(over.any(axis=0)) > 0.75 * w
                and sum('±' in t for t in self.words()) >= 2
            ):
                return
            rad = self.symbol(top[-1])
            bottom = self.symbol(*low)
            if rad and bottom:
                return _suggest(
                    _stack(r'\pm\sqrt{' + rad + '}', bottom), '请确认正负号、根号覆盖范围和下方一行。'
                )
        if k == 3 and len(top) == len(low) == 1:
            # A high prime beside a letter, followed by the curved membership sign.
            a, tick, op = b[:3]
            if not (
                tick[1] < a[1]
                and tick[0] > a[0] + 0.58 * a[2]
                and tick[2] < 0.35 * tick[3]
                and 0.3 < tick[3] / a[3] < 0.72
                and _mid(tick)[1] < a[1] + 0.25 * a[3]
                and 0.68 < op[2] / op[3] < 1.36
                and self.read(2) in ('E', '∈')
                and op[2] > 0.8 * op[3]
            ):
                return
            x, y, w, r = op
            curved = self.mask[y : y + r, x : x + w]
            if (
                curved[r // 3 : 2 * r // 3].sum(axis=1).max() < 0.36 * w
                or curved[: r // 10, : w // 4].any()
                or curved[-r // 10 :, : w // 6].any()
            ):
                return
            value = self.symbol(0)
            one, two = self.symbol(*top), self.symbol(*low)
            if (
                value
                and one
                and two
                and all(t.startswith((value + 'E', value + '∈')) for t in self.words())
                and self.words()
            ):
                return _suggest(
                    value + r'^{\prime}\in' + _stack(one, two), '请核对撇号、属于符号和括号内两行的先后。'
                )
        if k == 5 and len(top) == 1 and len(low) in (5, 6):
            # Absolute value, two-stroke comparison and bottom-open vs. top-open brackets.
            left, a, right = b[:3]
            lower = [i for i in low if b[i][3] > 0.06 * h]
            if not (
                len(lower) == 5
                and max(left[2] / left[3], right[2] / right[3]) < 0.18
                and min(left[3], right[3]) > a[3]
                and b[3][1] >= b[4][1] + b[4][3]
                and abs(_mid(b[3])[0] - _mid(b[4])[0]) < 0.4 * b[4][2]
                and sum('≤' in s for s in self.words()) >= 2
            ):
                return
            left_floor, num, slash, den, r = lower
            x, y, w, d = b[slash]
            part = self.mask[y : y + d, x : x + w]
            if not (
                _floor(self.mask, b[left_floor], 1)
                and _floor(self.mask, b[r], -1)
                and np.nonzero(part[: d // 4])[1].mean() - np.nonzero(part[-d // 4 :])[1].mean() > 0.42 * w
            ):
                return
            if any(abs(b[i][0] - b[r][0]) > b[r][2] or b[i][1] >= b[r][1] for i in low if i not in lower):
                return
            name, u, v, z = self.symbol(1), self.symbol(*top), self.symbol(num), self.symbol(den)
            if name and u and v and z and z.isdigit() and z != '0':
                return _suggest(
                    '|' + name + r'|\le' + _stack(u, r'\lfloor ' + v + '/' + z + r'\rfloor'),
                    '请确认绝对值、小于等于号和下行向下取整的边界。',
                )
        if k == 0 and len(top) == 2 and len(low) == 3:
            # Dotted lowercase character above a simple scalar sum.
            body, dot = sorted(top, key=lambda i: b[i][3], reverse=True)
            a, plus, z = low
            if (
                b[dot][3] < 0.15 * b[body][3]
                and b[dot][1] + b[dot][3] < b[body][1]
                and b[body][0] < _mid(b[dot])[0] < b[body][0] + b[body][2]
                and _cross(self.mask, b[plus])
                and self.read(body) in ('J', 'j')
                and self.symbol(z)
                and self.symbol(z).isdigit()
            ):
                label = _vote([s[1] for s in self.words() if re.fullmatch(r'\([a-z]\d+\)', s)])
                if label and label in self.words(a):
                    return _suggest(_stack('j', label + '+' + self.symbol(z)), '请核对上行的点和下行的加号。')

    def scripts(self):
        b = self.boxes
        if len(b) == 9:
            # A wider recrop may actually show the missing leading stroke.
            # Only prefix the fragment when the new ink is separate and centred.
            x, y, w, h = b[0]
            start = b[1][0]
            H = self.core.height
            if (
                w > 3.8 * h
                and 0.14 * H < w < 0.82 * H
                and x + w < start
                and start - x - w < 0.56 * H
                and 0.32 * H < y + h / 2 < 0.67 * H
                and b[1][3] > 0.8 * H
                and self.mask[y : y + h, x : x + w].any(axis=0).mean() > 0.94
            ):
                small = _Ink(
                    self.core.crop((start, 0, self.core.width, H)),
                    [(left - start, t, u, v) for left, t, u, v in b[1:]],
                    self.reader,
                )
                child = small.scripts()
                if child and child.get('check_prefix') and child.get('fragment', '').endswith('_{0}'):
                    return _options(
                        ['-' + child['fragment'][:-4] + '_{' + v + '}' for v in '06'],
                        '左边读到了独立的短横。请核对是否为负号，以及末尾下标是 0 还是 6。',
                    )
        if len(b) == 12 and _equal_marks(b[4:6]) and _bar(b[7]):
            # A low index can touch the repeated variable. Match its letter in
            # two places, never assume a recurrence or insert an identity.
            head = self.words(0, 1, 2, 3)
            tail = {
                s
                for s in self.lean(9, 10, 11, angles=(-15, -8, 0, 8, 15, 22))
                if re.fullmatch('[A-Z][a-z]', s)
            }
            common = [s for s in head if re.fullmatch(r'[A-Z][a-z]\+\d', s) and s[:2] in tail]
            sign = self.read(6, 7, 8)
            if (
                len(set(common)) == 1
                and re.fullmatch(r'2-[A-Z]', sign)
                and self.symbol(8) == sign[2]
                and self.symbol(3) == common[0][-1]
                and all(_mid(b[i])[1] > 0.65 * self.core.height for i in (2, 3, 11))
            ):
                x, y, w, h = b[6]
                patch = self.mask[y : y + h, x : x + w]
                if (
                    w < 0.48 * h
                    and min(np.count_nonzero(a.any(axis=0)) for a in (patch[: h // 7], patch[-h // 7 :]))
                    > 0.33 * w
                ):
                    a, index, _, digit = common[0]
                    return _options(
                        [
                            a + '_{' + index + '+' + digit + '}=' + symbol + sign[1:] + a + '_{' + index + '}'
                            for symbol in ('2', 'I')
                        ],
                        '中间的竖笔有上下短横，请区分数字 2 和大写 I，并核对两处下标。',
                    )
        if (
            len(b) == 8
            and b[0][3] > 0.8 * self.core.height
            and b[3][3] > 0.8 * self.core.height
            and self.symbol(1, 2) == 'I'
        ):
            if (
                _bar(b[1])
                and _bar(b[6])
                and sum('>' in word for word in self.words()) == 3
                and self.lean(7, angles=(-30, -22, -15)).count('0') >= 2
            ):
                return dict(
                    kind='handwriting',
                    fragment='|' + self.symbol(1, 2) + '|>' + self.symbol(1, 2) + '_{0}'
                    if any('|I|>' in s for s in self.words())
                    and 'T' in self.words(5)
                    and b[6][1] >= b[5][1] + b[5][3]
                    and _mid(b[7])[1] > _mid(b[5])[1]
                    else '',
                    check_prefix=True,
                    prompt='左侧只看见竖线。请对照原稿确认开头是否有负号，再核对两处 I 和下标 0 或 6。',
                )
        if (
            len(b) == 20
            and _equal_marks(b[10:12])
            and _delimiter(self.mask, b[12], 1) == 'pmatrix'
            and _delimiter(self.mask, b[-1], -1) == 'pmatrix'
        ):
            top, low = self.read(13, 16, 18), self.read(14, 15, 17)
            name = self.read(2, 3, 4, 5)
            if (
                re.fullmatch('[A-Z]{2}', name)
                and all(re.fullmatch(r'[a-zA-Z]-\d', s) for s in (top, low))
                and _bar(b[15])
                and _bar(b[16])
                and self.symbol(8) == low[0]
                and top[0].lower() == _vote(self.lean(6), 3) == _vote(self.lean(13), 3)
            ):
                reading = loop_function(self, name, top, low, _stack)
                if reading:
                    return reading
                return dict(
                    kind='handwriting',
                    prompt=f'左端符号不清楚。读到 {name}，等号右侧上行像 {top.lower()}，下行像 {low}。请核对 m 与 n、下标和左端，再手动填入。',
                )

    def unfinished(self):
        b = self.boxes
        if len(b) not in (4, 11, 12, 13, 14) or self.core.height > 240:
            return
        cut = self.core.height * 0.57
        top = [] if len(b) == 4 else [i for i, v in enumerate(b) if v[1] + v[3] < cut]
        bot = [i for i, v in enumerate(b) if not top or v[1] > cut]
        if (
            len(top) + len(bot) != len(b)
            or len(bot) not in (4, 5)
            or not _equal_marks([b[t] for t in bot[-2:]])
        ):
            return
        if len(bot) == 5:
            piece, main = map(b.__getitem__, bot[:2])
            if (
                piece[0] + piece[2] <= main[0]
                or piece[3] > 0.45 * main[3]
                or not top
                or self.symbol(*bot[:2]) != self.symbol(bot[1])
                or self.read(*bot) != self.read(*bot[:3]) + '='
                or not self.read(*bot[:3])
            ):
                return
        a, x, e, _ = bot[-4:]
        if not (b[a][3] > 0.68 * b[x][3] and b[e][0] - (b[x][0] + b[x][2]) > b[x][3]):
            return
        angles = (-22, -15, -8, 0, 8, 15, 22)
        lhs = _vote([s.replace(' ', '') for s in self.lean(a, x, angles=angles)], 4)
        if not lhs or not re.fullmatch('[0-9][a-z]', lhs) or self.symbol(a) != lhs[0]:
            return
        complete = lhs + '='
        if (
            complete not in self.words(*bot)
            and sum(s.replace(' ', '') == complete for s in self.lean(*bot, angles=angles)) < 5
        ):
            return
        if top:
            if self.read(*top) == '' or not re.fullmatch(r'\d[a-z][+-]\d=\d{1,2}', self.read(*top)):
                return
            if not self.read(*top).startswith(lhs) or not any(
                _equal_marks([b[i], b[j]]) for i, j in zip(top, top[1:])
            ):
                return
            complete = self.read(*top) + '\n' + complete
        return _suggest(complete, '末尾等号后没有读到数字，请对照原稿补写，或保留空白。')

    def inline(self):
        b = self.boxes
        if (
            len(b) == 3
            and 0.57 * self.core.height < b[1][3]
            and b[0][0] + b[0][2] < b[1][0] < b[2][0] - b[1][2]
        ):
            hit = re.fullmatch(r'([a-zA-Z])∉([A-Z])', self.read())
            if hit and self.symbol(0) == hit[1] and self.symbol(2) == hit[2]:
                return _suggest(hit[1] + r'\notin ' + hit[2], '请核对不属于符号上的斜线和两侧字母。')
        if len(b) == 7:
            hit = re.fullmatch(r'([A-Z])\((\d),(\d)\)', self.read())
            if (
                hit
                and b[4][1] > _mid(b[3])[1]
                and all(self.symbol(i) == s for i, s in zip((0, 3, 5), hit.groups()))
            ):
                return _suggest(hit[0], '请核对点名、逗号和两个坐标。')
        if len(b) == 9 and _equal_marks(b[1:3]):
            hit = re.fullmatch(r'([A-Z])=[1Il]n\((-?)([a-z])\)', self.read())
            if (
                hit
                and hit[2] == '-'
                and _bar(b[6])
                and b[3][3] > 1.45 * b[4][3]
                and b[3][2] < 0.32 * b[3][3]
                and self.read(3, 4) in ('ln', 'In', '1n')
                and self.symbol(0) == hit[1]
                and _vote(self.lean(8, angles=(6, 12, 18))) == hit[3]
            ):
                return _suggest(
                    hit[1] + '=ln(-' + hit[3] + ')',
                    '竖笔可能是 l、I 或 1。请确认这里是自然对数，并核对负号和括号内的字母。',
                )
        if len(b) == 11:
            hit = re.fullmatch(r'([A-Z])=([A-Z])\(([a-zA-Z])\(([a-zA-Z])\)\)', self.read())
            if (
                hit
                and self.symbol(0, 1) == hit[1]
                and min(b[i][3] for i in (5, 7, 9, 10)) > 0.73 * self.core.height
            ):
                mid, inner = self.symbol(6), self.read(7, 8, 9)
                if (
                    mid
                    and mid == hit[3].upper()
                    and inner == '(' + hit[4].upper() + ')'
                    and 0.8 < b[6][3] / b[8][3] < 1.25
                ):
                    return _suggest(
                        hit[1] + '=' + hit[2] + '(' + mid + inner + ')',
                        '局部读法与整行大小写不同。请核对括号内两个字母的大小写。',
                    )
            hit = re.fullmatch(r'([A-Za-z])(\d\d)=\(([A-Za-z]/[A-Za-z])\)([A-Za-z])', self.read())
            if (
                hit
                and _equal_marks(b[3:5])
                and self.read(1, 2) == hit[2]
                and self.read(6, 7, 8) == hit[3]
                and self.symbol(10) == hit[4]
                and min(_mid(b[t])[1] for t in (1, 2)) > _mid(b[0])[1]
                and _mid(b[10])[1] < _mid(b[9])[1] - 0.2 * b[9][3]
            ):
                return _options(
                    [
                        hit[1] + '_{' + hit[2] + '}=(' + hit[3] + ')^{' + p + '}'
                        for p in (hit[4], hit[4].swapcase())
                    ],
                    '指数的大小写不确定，请先选择，再核对下标和括号。',
                )
        if len(b) == 15 and b[3][3] > 0.7 * self.core.height and b[-1][3] > 0.48 * self.core.height:
            # Resolve the conventional axes only when all three subscripts are present
            # and the apparent "2" has a straight top and a descending diagonal.
            s = _vote([s.replace('.', '') for s in self.words()], 3)
            hit = s and re.fullmatch(r'([A-Z])=\(\1x,\1y,\1[2z]\)', s)
            if (
                hit
                and all(_mid(b[i])[1] > _mid(b[j])[1] for i, j in [(6, 5), (10, 8), (13, 12)])
                and all(b[i][1] > 0.7 * self.core.height for i in (7, 11))
                and self.symbol(6) == 'X'
                and self.symbol(12) == hit[1]
                and _vote(self.lean(8, angles=(-24, -18, -12, -6, 0, 6, 12, 18, 24)), 5) == hit[1].lower()
            ):
                x, y, w, h = b[13]
                part = self.mask[y : y + h, x : x + w]
                if (
                    np.count_nonzero(part[: h // 6].any(axis=0)) > 0.54 * w
                    and np.median(np.nonzero(part[h // 6 : h // 3])[1])
                    > np.median(np.nonzero(part[h // 2 : 2 * h // 3])[1]) + 0.14 * w
                ):
                    name = hit[1].lower()
                    return _suggest(
                        name + '=(' + ','.join(name + '_{' + s + '}' for s in 'xyz') + ')',
                        '按三处下标排列给出候选。请确认最后一个下标是 z 还是 2，并核对变量大小写。',
                    )
        if len(b) == 10 and _equal_marks(b[1:3]):
            hit = re.fullmatch(r'([A-Z])=1\+[A-Za-z]\+([a-z])(\d)', self.read())
            if (
                hit
                and self.symbol(3) == '1'
                and self.symbol(5) == '1'
                and self.read(8, 9) == hit[2] + hit[3]
                and self.symbol(9)
                and all(self.lean(i).count(hit[3]) >= 2 for i in (6, 9))
                and all(self.read(i) == '+' for i in (4, 7))
                and all(_mid(b[j])[1] < _mid(b[i])[1] - 0.3 * b[i][3] for i, j in ((5, 6), (8, 9)))
            ):
                # Show the two stems explicitly. Do not choose between 1 and l by evaluating.
                tail = '^{' + hit[3] + '}+' + hit[2] + '^{' + hit[3] + '}'
                return _options(
                    [name + '=1+' + stem + tail for name in (hit[1], hit[1].lower()) for stem in ('l', '1')],
                    '两个上标形状接近。请确认变量大小写、竖笔和两个指数。',
                )

    def fractions(self):
        b = self.boxes
        if len(b) == 4 and _bar(b[0]) and _bar(b[1]):
            minus, bar, den, num = b
            if (
                minus[0] + minus[2] < bar[0]
                and num[1] + num[3] < bar[1] < bar[1] + bar[3] < den[1]
                and all(bar[0] < _mid(q)[0] < bar[0] + bar[2] for q in (num, den))
                and abs(_mid(minus)[1] - _mid(bar)[1]) < 0.45 * bar[2]
                and self.core.width < 2 * self.core.height
            ):
                a, c = self.symbol(3), self.symbol(2)
                if (
                    a
                    and a.isdigit()
                    and c
                    and c.isdigit()
                    and c != '0'
                    and all(_vote(self.lean(i), 3) == self.symbol(i) for i in (2, 3))
                ):
                    return _suggest(
                        r'-\frac{' + a + '}{' + c + '}', '左侧有独立的短横，请确认负号在整个分数外。'
                    )
        if len(b) in (5, 6) and b[0][2] > 0.70 * self.core.width and _bar(b[0]) and _bar(b[3]):
            if len(b) == 6 and (b[5][2] > 0.04 * self.core.width or b[5][3] > 0.04 * self.core.height):
                return
            a, c, d = self.symbol(1), self.symbol(4), self.symbol(2)
            if (
                all(x and x.isdigit() for x in (a, c, d))
                and d != '0'
                and b[2][1] > _mid(b[0])[1]
                and all(_mid(b[i])[1] < b[0][1] for i in (1, 3, 4))
                and _vote(self.words()) == a + '-' + c
                and _vote(self.lean(2), 3) == d
            ):
                return _suggest(
                    r'\frac{' + a + '-' + c + '}{' + d + '}', '请注意分子中的减号与下方的分数线。'
                )
        if len(b) not in (12, 13) or not (_bar(b[0]) and _bar(b[8]) and _equal_marks(b[6:8])):
            return
        if len(b) > 12 and not (b[-1][1] == 0 and b[-1][3] < self.core.height * 0.04):
            return
        for bar, upper, lower in [(0, [1, 3, 5], [2, 4]), (8, [9], [10])]:
            x, y, w, h = b[bar]
            if not all(x < _mid(b[i])[0] < x + w for i in upper + lower):
                return
            if not all(b[i][1] + b[i][3] < y for i in upper) or not all(b[i][1] > y + h for i in lower):
                return
        upper, lower = self.read(1, 3, 5), self.read(2, 4)
        if (
            not re.fullmatch(r'\d[a-z]\d', upper)
            or not re.fullmatch(r'\d' + upper[1], lower)
            or upper[0] != self.symbol(9)
            or lower[0] != self.symbol(10)
            or _mid(b[5])[1] >= _mid(b[3])[1] - 0.36 * b[3][3]
            or b[11][0] < b[8][0] + b[8][2]
        ):
            return
        # The last factor is ambiguous on chalkboards. Supply alternatives only
        # if the line reader actually saw a second letter by the right fraction.
        variants = {t[-1] for t in self.words() if re.search(r'=#(?:[a-z])$', t)} - {upper[1]}
        if len(variants) == 1 and any(word.endswith(upper[1]) for word in self.lean(9, 10, 11)):

            def value(v):
                return (
                    r'\frac{'
                    + upper[0]
                    + v
                    + '^'
                    + upper[2]
                    + '}{'
                    + lower[0]
                    + v
                    + r'}=\frac{'
                    + upper[0]
                    + '}{'
                    + lower[0]
                    + '}'
                    + v
                )

            return _options(
                [value(upper[1]), value(variants.pop())],
                '黑板上的三个字母有不同读法。如果并非同一变量，请手动修改。',
            )

    def photo(self):
        b = self.boxes
        if (
            len(b) == 6
            and b[1][3] > 0.58 * self.core.height
            and b[5][3] > 0.50 * self.core.height
            and _mid(b[1])[0] < b[3][0] < b[4][0]
        ):
            var = self.symbol(1)
            if (
                not var
                or not var.isalpha()
                or sum(bool(re.fullmatch(var + r'=\d', s)) for s in self.words()) < 2
            ):
                return
            votes = self.lean(4, 5, angles=(-24, -18, -12, -6, 0, 6, 12, 18, 24))
            tilt = _vote(votes, 4)
            direct = self.symbol(4, 5)
            if tilt and direct and {tilt, direct} == {'2', '7'}:
                return _options(
                    [var + '=' + v for v in (direct, tilt)],
                    '原图与倾斜校正读法不同。请对照数字下方的收笔选择 2 或 7。',
                )


def read_details(image, reader):
    if not (60 <= image.height <= 540 and 72 <= image.width <= 1440):
        return
    gray = ImageOps.autocontrast(image.convert('L'), cutoff=1)
    dark_board = np.median(np.asarray(gray)) < 128
    if dark_board:
        gray = ImageOps.invert(gray)
    core = tight_crop(gray)
    if core is None or core.height < 40:
        return
    mask = (np.asarray(core) < 118).astype('uint8')
    if not 0.009 < mask.mean() < 0.24:
        return
    n, _, stats, _ = cv2.connectedComponentsWithStats(mask, 8)
    if n > 450:
        return
    boxes = sorted(tuple(map(int, p[:4])) for p in stats[1:] if p[4] >= 12)
    if 80 < n and not dark_board and 1.5 < image.width / image.height < 5 and 8 <= len(boxes) <= 130:
        color = np.asarray(image.convert('RGB').resize((96, 48)))
        if np.mean(np.ptp(color, axis=2) > 28) > 0.25:
            if hit := ruled(_Ink(core, boxes, reader)):
                return hit
    if n > 320 or image.width > 1250:
        return
    if image.width < 130:
        return small_power(_Ink(core, boxes, reader)) if dark_board else None
    if n > 80 or len(boxes) > 20:
        if read := dusty_fraction(_Ink(core, boxes, reader), image):
            return read
        if n > 80:
            return
    if len(boxes) == 22:
        return nested_index(_Ink(core, boxes, reader), _stack)
    if len(boxes) in (1, 2):
        return pen_marks(_Ink(core, boxes, reader))
    if not 3 <= len(boxes) <= 20:
        return
    ink = _Ink(core, boxes, reader)
    if core.height < 104:
        if hit := short_board(ink) or board_arithmetic(ink):
            return hit
        if (
            image.width > 2.6 * image.height
            and np.mean(np.ptp(np.asarray(image.convert('RGB')), axis=2) > 20) > 0.07
        ):
            return ink.unfinished() or chalk(ink, image, gray)
        return chalk(ink, image, gray) or separated_coordinate(ink)
    return (
        ink.square()
        or ink.column()
        or ink.inline()
        or ink.photo()
        or ink.fractions()
        or ink.unfinished()
        or ink.scripts()
        or chalk(ink, image, gray)
        or coordinates(ink)
        or detached(ink, _stack, _cross)
        or pen_marks(ink)
        or nested_marks(ink)
        or joined_coordinate(ink)
        or separated_coordinate(ink)
    )
