"""The collectible look: one gold card for the year and one card per AI. Every picture is a formula, drawn with half blocks
(one character = two square pixels). Needs a terminal with 24-bit colour; the plain box in tokenmax.py is the fallback."""
import colorsys, math
from math import atan2, cos, exp, hypot, pi, sin

GLYPHS = {  # 4x7 pixels, some wider
    '0': '.##. #..# #..# #..# #..# #..# .##.', '1': '.#. ##. .#. .#. .#. .#. ###', '2': '.##. #..# ...# ..#. .#.. #... ####',
    '3': '###. ...# ...# .##. ...# ...# ###.', '4': '#..# #..# #..# #### ...# ...# ...#', '5': '#### #... ###. ...# ...# #..# .##.',
    '6': '.##. #... #... ###. #..# #..# .##.', '7': '#### ...# ...# ..#. ..#. .#.. .#..', '8': '.##. #..# #..# .##. #..# #..# .##.',
    '9': '.##. #..# #..# .### ...# ...# .##.', ',': '.. .. .. .. .. .# .# #.', '.': '. . . . . . #', 'B': '###. #..# #..# ###. #..# #..# ###.',
    'M': '#...# ##.## #.#.# #.#.# #...# #...# #...#', 'K': '#..# #..# #.#. ##.. #.#. #..# #..#', 'T': '##### ..#.. ..#.. ..#.. ..#.. ..#.. ..#..',
    'O': '.##. #..# #..# #..# #..# #..# .##.', 'E': '#### #... #... ###. #... #... ####', 'N': '#...# ##..# ##..# #.#.# #..## #..## #...#',
    'A': '.##. #..# #..# #### #..# #..# #..#', 'X': '#...# #...# .#.#. ..#.. .#.#. #...# #...#'}


def mix(a, b, t): t = max(0, min(1, t)); return tuple(p + (q - p) * t for p, q in zip(a, b))
def ramp(t, *c): t = max(0, min(.9999, t)) * (len(c) - 1); return mix(c[int(t)], c[int(t) + 1], t - int(t))
def hexa(s): return tuple(int(s[i:i + 2], 16) for i in (0, 2, 4))
def hsv(h, s, v): return tuple(255 * c for c in colorsys.hsv_to_rgb(h % 1, s, v))
def glow(d, w): return exp(-(d / w) ** 2)
def noise(i, j=0): n = sin(i * 127.1 + j * 311.7) * 43758.5453; return n - math.floor(n)


# ---- pictures: x runs from -1 to 1, y is in the same unit and grows downwards, 0 is the middle of the picture
def sun(x, y):  # Claude: a warm hand-cut sunburst
    y -= .02; r = hypot(x, y); a = atan2(y, x); ray = .5 + .5 * cos(a * 14 + .5 * sin(a * 3)); edge = .30 + .42 * ray ** 2 + .05 * sin(a * 5 + 1)
    c = ramp(r / 1.15, hexa('7a2e1c'), hexa('4a1a14'), hexa('1d0b0c')); c = mix(c, hexa('d97757'), .35 * glow(r, .6))
    c = mix(c, ramp(r / .7, hexa('fff1dc'), hexa('f6b48c'), hexa('d9653f')), (edge - r) * 16 + .5)
    return mix(c, hexa('fffaf0'), glow(r, .16))


def sea(x, y):  # DeepSeek: light falling into deep water
    c = ramp((y + .7) / 1.3, hexa('8fe3ff'), hexa('2b7fff'), hexa('0c2f9c'), hexa('050f3d'))
    for i in range(5): c = mix(c, hexa('e8fbff'), .34 * glow(x + .15 - (i - 2) * .30 - y * (.12 + .1 * (i - 2)), .055) * (1 - (y + .7) / 1.1))
    for i in range(4):
        top = -.02 + .15 * i + .07 * sin(x * (4.2 - .5 * i) + i * 2.1) + .03 * sin(x * 9 + i); c = mix(c, ramp(i / 3, hexa('2563e8'), hexa('143fae'), hexa('0a2575'), hexa('040c33')), (y - top) * 26)
        c = mix(c, hexa('9fdcff'), .75 * glow(y - top, .017) * (1 - i * .2))
    for i in range(9): c = mix(c, hexa('d6f6ff'), .9 * glow(hypot(x - 1.8 * noise(i) + .9, y - .5 * noise(i, 5) - .0), .022))
    return c


def prism(x, y):  # Codex: hexagons turning into the distance
    r = hypot(x, y) + 1e-6; a = atan2(y, x) + .55 * math.log(r + .08); s = pi / 3; d = r * cos((a % s) - s / 2); t = math.log(d + .02) * 2.6; f = t % 1
    side = int((a % (2 * pi)) / s); c = mix(hexa('04110f'), ramp((side % 3) / 2, hexa('0b4a40'), hexa('13806a'), hexa('1fb890')), .25 + .6 * f)
    c = mix(c, hexa('eafff7'), .85 * glow(min(f, 1 - f), .09)); return mix(c, hexa('ffffff'), glow(r, .09))


def enso(x, y):  # OpenCode Zen: one brush stroke on paper, raked sand around it
    r = hypot(x * 1.02, y * 1.05); a = (atan2(y, x) + pi * 1.32) % (2 * pi) / (2 * pi); paper = mix(hexa('efe6d2'), hexa('e2d6bb'), .5 + .5 * sin(r * 46) * (1 if r > .62 else 0))
    w = .115 * (1 - .75 * a) + .012 * sin(a * 40); dry = .75 + .25 * sin(r * 130 + a * 9) if a > .55 else 1
    c = mix(paper, hexa('1b1916'), ((w - abs(r - .43 - .03 * sin(a * 6))) * 28 + .3) * dry * (1 if a < .93 else 0)); d = max(abs(x - .70), abs(y - .36))
    return mix(c, hexa('c8372d'), (.065 - d) * 60)


def gem(x, y):  # Local AI: a cut stone, grown at home
    c = ramp((y + .7) / 1.4, hexa('2a0f45'), hexa('160828')); c = mix(c, hexa('b05cff'), .35 * glow(hypot(x, y), .55)); top, w = -.40, .62
    if y < -.12: half = w * (.62 + .38 * (y - top) / .28)
    else: half = w * (1 - (y + .12) / .66)
    if y > top - .01 and abs(x) < half:
        u = x / max(half, .01); k = int((u + 1) * 2.5); row = 0 if y < -.12 else 1; tri = (u * 2.5 + 2.5) % 1 > (y - top) / .28 if row == 0 else 0
        l = noise(k + 3, row * 2 + tri + 1); c = ramp(.12 + .8 * l, hexa('4b1391'), hexa('9b3df0'), hexa('ff6bd6'), hexa('ffe3fb'))
        e = min(abs((u + 1) * 2.5 % 1), 1 - (u + 1) * 2.5 % 1) * half / 2.5; c = mix(c, hexa('ffe9ff'), .75 * glow(e, .012) + .8 * glow(y + .12, .016) + .6 * glow(half - abs(x), .02))
    for px, py, s in ((-.42, -.42, .16), (.60, .18, .11), (.36, -.50, .09)): c = mix(c, (255, 255, 255), 1.2 * exp(-(abs(x - px) * abs(y - py)) / (s * s * .012)) * glow(hypot(x - px, y - py), s))
    return c


def routes(x, y):  # OpenRouter: many ways through one point
    c = ramp((x + 1) / 2, hexa('0d1420'), hexa('131a33')); hues = ('5eead4', 'a3e635', 'facc15', 'fb923c', 'f472b6', '818cf8')
    for i, h in enumerate(hues):
        o = (i - 2.5) * .21; end = (((i * 5 + 2) % 6) - 2.5) * .21; s = abs(x) ** 1.5 / (abs(x) ** 1.5 + .13) * 1.15; line = (o if x < 0 else end) * s
        c = mix(c, hexa(h), glow(y - line, .028) + .22 * glow(y - line, .09))
    r = hypot(x, y); c = mix(c, hexa('ffffff'), (.12 - r) * 40); return mix(c, hexa('131a33'), (.055 - r) * 50)


def twins(x, y):  # Gemini: two stars around each other
    c = ramp((x - y + 1.4) / 2.8, hexa('101a5c'), hexa('3b2a9e'), hexa('8a3fb0'), hexa('d9628f')); c = mix(c, hexa('070a24'), .45 + .25 * sin(x * 3 + 2 * sin(y * 4)))
    for i in range(26): c = mix(c, hexa('ffffff'), (.35 + .6 * noise(i, 2)) * glow(hypot(x - 2 * noise(i) + 1, y - 1.3 * noise(i, 7) + .65), .013))
    u = x * cos(.5) + y * sin(.5); v = -x * sin(.5) + y * cos(.5)
    for k in (.52, .70): c = mix(c, hexa('cbd5ff'), .55 * glow(hypot(u, v * 2.3) - k, .016))
    for px, py, col in ((-.40, -.20, 'a9c7ff'), (.40, .20, 'ffc2dd')): d = hypot(x - px, y - py); c = mix(c, hexa(col), .75 * glow(d, .19)); c = mix(c, (255, 255, 255), glow(d, .075) * 1.2 + exp(-abs((x - px) * (y - py)) / .0006) * glow(d, .20))
    return c


def rings(hue):  # any other provider: its own colour, picked from its name
    def art(x, y):
        a = hypot(x + .3, y); b = hypot(x - .3, y); f = .5 + .25 * (sin(a * 22) + sin(b * 22)); return mix(hsv(hue, .8, .12), hsv(hue + .08 * x, .6, .95), f ** 2)
    return art


# ---- who gets which card: first match wins, so every token is on exactly one card. (name, test(provider, model), picture, accent, body, ink)
SET = [('Local AI', lambda p, m: p == 'Local', gem, 'e08bff', '160828', 'f3e6ff'),
       ('Claude', lambda p, m: p == 'Anthropic', sun, 'ff9e78', '1d0b0c', 'ffeadd'),
       ('Codex', lambda p, m: p == 'OpenAI', prism, '4be3b8', '04110f', 'e2fff6'),
       ('DeepSeek', lambda p, m: 'deepseek' in m.lower(), sea, '74c7ff', '050f3d', 'e3f4ff'),
       ('OpenCode Zen', lambda p, m: p == 'OpenCode Zen', enso, 'b02a21', 'e9dfc8', '2a251e'),
       ('OpenRouter', lambda p, m: p == 'OpenRouter', routes, 'c4f05a', '101728', 'eef3ff'),
       ('Gemini', lambda p, m: p == 'Google', twins, 'b9c4ff', '0b0e2e', 'eef0ff')]
TIERS = [(1e10, 'MYTHIC'), (1e9, 'LEGENDARY'), (1e8, 'EPIC'), (1e6, 'RARE'), (0, 'COMMON')]


def foil(tier, x, y):
    """Colour of the card's edge, by how many tokens it holds."""
    s = .5 + .5 * sin((x * .9 + y * 1.3) * 5)
    if tier == 'MYTHIC': return mix(hsv(.42 * x + .33 * y, .42, 1), (255, 255, 255), .5 * s ** 4)
    a, b = {'LEGENDARY': ('a8741a', 'fff0b0'), 'EPIC': ('6d3bd1', 'e2ccff'), 'RARE': ('5d7f99', 'e4f3ff')}.get(tier, ('6b4a36', 'd9a984')); return mix(hexa(a), hexa(b), s ** 2)


def edge(x, y, w, h):
    a, b = min(x, w - x), min(y, h - y); return min(a, b) < 1 or max(a, b) < 2


class Canvas:
    """w characters wide, h rows high. Pixels are half a row high; text sits on top of them."""
    def __init__(self, w, h, paint, aa=2):
        self.w, self.h, self.text = w, h, {}; self.px = []
        for y in range(2 * h):
            line = []
            for x in range(w):
                s = [paint(x + (i + .5) / aa, y + (j + .5) / aa) for i in range(aa) for j in range(aa)]; line.append(tuple(sum(c[k] for c in s) / len(s) for k in range(3)))
            self.px.append(line)

    def round(self, *cut):  # leaves out that many pixels in the first rows of each corner
        for y, n in enumerate(cut):
            for x in range(n):
                for yy in (y, -1 - y): self.px[yy][x] = self.px[yy][-1 - x] = None

    def write(self, x, row, s, colour, bold=False):
        x = {'<': 3, '>': self.w - 3 - len(s), '^': (self.w - len(s)) // 2}.get(x, x)
        for i, c in enumerate(s):
            if c != ' ' and 0 <= x + i < self.w: self.text[row, x + i] = (c, colour, bold)

    def big(self, y, s, colour):
        """Pixel letters, centred. colour(x, y) with both from 0 to 1."""
        g = [GLYPHS[c].split() for c in s]; w = sum(len(k[0]) + 1 for k in g) - 1; x0 = x = (self.w - w) // 2
        for k in g:
            for j, line in enumerate(k):
                for i, c in enumerate(line):
                    if c == '#':
                        self.px[y + j][x + i] = colour((x + i - x0) / w, min(1, j / 6)); under = self.px[y + j + 1][x + i + 1]
                        if (i + 1 >= len(line) or j + 1 == len(k) or k[j + 1][i + 1] != '#') and under: self.px[y + j + 1][x + i + 1] = mix(under, (0, 0, 0), .5 if sum(under) < 380 else .13)
            x += len(k[0]) + 1

    def lines(self):
        num = lambda c: ';'.join(str(max(0, min(255, round(v)))) for v in c); out = []
        for r in range(self.h):
            o = []; last = None
            for x in range(self.w):
                a, b = self.px[2 * r][x], self.px[2 * r + 1][x]; t = self.text.get((r, x))
                if t and a and b: st, ch = f"\x1b[0;{'1;' if t[2] else ''}38;2;{num(t[1])};48;2;{num(mix(a, b, .5))}m", t[0]
                elif a and b: st, ch = f'\x1b[0;38;2;{num(a)};48;2;{num(b)}m', '▀'
                elif a or b: st, ch = f'\x1b[0;38;2;{num(a or b)}m', '▀' if a else '▄'
                else: st, ch = '\x1b[0m', ' '
                o.append(ch if st == last else st + ch); last = st
            out.append(''.join(o) + '\x1b[0m')
        return out


def short(n):
    for d, s in ((1e9, 'B'), (1e6, 'M'), (1e3, 'K')):
        if n >= d: v = n / d; return (f'{v:.2f}' if v < 10 else f'{v:.1f}' if v < 100 else f'{v:.0f}') + s
    return str(n)


def who(provider, model): return next((s for s in SET if s[1](provider, model or '')), None)


def tier(n): return next(t for v, t in TIERS if n >= v)


def pick(rows):
    """rows: (provider, model, day, tokens). Returns the cards of the set, largest first."""
    found = {}
    for p, m, d, n in rows:
        m = m or ''; s = who(p, m) or next((c['set'] for c in found.values() if c['set'][0] == p), None)
        if not s: h = sum(map(ord, p)) * .137; s = (p, None, rings(h), *('%02x%02x%02x' % tuple(map(int, hsv(h, *v))) for v in ((.45, 1), (.7, .10), (.08, 1))))
        c = found.setdefault(s[0], dict(set=s, total=0, models={}, days={})); c['total'] += n; c['models'][m] = c['models'].get(m, 0) + n; c['days'][d] = c['days'].get(d, 0) + n
    return sorted(found.values(), key=lambda c: -c['total'])


def date(d): return ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'][int(d[5:7]) - 1] + ' ' + str(int(d[8:]))


W, H, ART = 36, 27, 27  # card size in characters, height of the picture in pixels


def card(c, n, of, total, year):
    name, _, art, accent, body, ink = c['set']; accent, body, ink = hexa(accent), hexa(body), hexa(ink); rank = tier(c['total']); dim = mix(body, ink, .62)

    def paint(x, y):
        if edge(x, y, W, 2 * H): return foil(rank, x / W, y / W)
        a = art((x - W / 2) / (W / 2), (y - ART / 2) / (W / 2)); return mix(a, body, (y - ART + 6) / 6) if y < ART else body
    k = Canvas(W, H, paint); k.round(1)
    k.big(ART + 4, short(c['total']), lambda x, y: mix(mix(accent, (255, 255, 255), .45) if sum(body) < 380 else accent, accent, y))
    k.write('^', ART // 2, ' '.join(name.upper()), ink, True)
    model = max(c['models'], key=c['models'].get).split('/')[-1] or 'not recorded'; best = max(c['days'], key=c['days'].get); r = 20
    for a, b in (('tokens', f"{c['total']:,}"), ('share', f"{100 * c['total'] / total:.1f}%" if c['total'] > total / 1000 else 'under 0.1%'), ('model', model if len(model) < 25 else model[:23] + '…'), ('top day', f"{date(best)}, {short(c['days'][best])}")):
        k.write('<', r, a, dim); k.write('>', r, b, ink); r += 1
    k.write('<', H - 2, f'{n}/{of}', accent, True); k.write('^', H - 2, '· ' + rank + ' ·', accent, True); k.write('>', H - 2, str(year), accent, True)
    return k.lines()


GOLD = [hexa(c) for c in ('8a5a12', 'ffe9a3', 'c98f2b', 'fff6cf', 'b67a1e')]
MW, MH = 76, 25


def main_card(year, total, updated, status, cards):
    def paint(x, y):
        u, v = x / MW, y / MW
        if edge(x, y, MW, 2 * MH): return ramp((u * 1.5 + v * 1.2) % 1, *GOLD, GOLD[0])
        dx, dy = u - .5, v - .30; r = hypot(dx, dy); a = atan2(dy, dx); c = ramp(r * 1.5, hexa('2b1d3f'), hexa('151126'), hexa('0a0812'))
        wave = .5 + .5 * sin(r * 40 - 1.1 * sin(a * 6)); sheen = hsv(.08 + .9 * u + .5 * v, .55, 1)  # banknote rosette in holographic ink
        c = mix(c, sheen, .20 * wave ** 5 * min(1, r * 5)); return mix(c, sheen, .16 * glow(u + v * .9 - .42, .035) + .10 * glow(u + v * .9 - .52, .012) + .16 * glow(u + v * .9 - 1.12, .05))
    k = Canvas(MW, MH, paint); k.round(1); cream, dim = hexa('fff3d1'), hexa('b9a67c')
    k.write(4, 2, 'LIMITED EDITION', hexa('e9bf62'), True); k.write(MW - 4 - 10, 2, 'No. 1 of 1', hexa('e9bf62'), True)
    k.big(9, 'TOKENMAX', lambda x, y: ramp(.75 * y + .25 * x, hexa('fff8dc'), hexa('f2c75c'), hexa('a86c17')))
    k.write('^', 9, ' '.join(str(year)), cream, True); k.write('^', 10, f'January 1 - December 31, {year}', dim)
    k.write('^', 12, 'TOTAL TOKENS USED', hexa('e9bf62'), True); s = f'{total:,}'
    k.big(27, s, lambda x, y: mix(hsv(.09 + .62 * x, .30, 1), (255, 255, 255), .55 - .5 * y))
    x = 5; w = MW - 10; left = total or 1; big = [c for c in cards if c['total'] > left / 200]; wide = [max(1, round(w * c['total'] / left)) for c in big]
    if big: wide[0] += w - sum(wide)  # one strip, coloured like the cards; the largest one takes the rounding
    for c, n in zip(big, wide):
        for j in range(x, x + n): col = hexa(c['set'][3]); k.px[38][j] = mix(col, (255, 255, 255), .25); k.px[39][j] = col
        x += n
    top = [(c['set'][0], 100 * c['total'] / left, hexa(c['set'][3])) for c in big]; words = [f'■ {a} {b:.0f}%' for a, b, _ in top]
    while words and len('   '.join(words)) > w: words.pop()
    x = (MW - len('   '.join(words))) // 2
    for t, (_, _, col) in zip(words, top): k.write(x, 20, '■', col); k.write(x + 2, 20, t[2:], cream); x += len(t) + 3
    k.write(4, 22, f'Last updated: {updated}', dim); k.write(MW - 4 - len(status), 22, status, dim)
    return k.lines()


def side_by_side(blocks, gap=2): return [(' ' * gap).join(l) for l in zip(*blocks)]


def album(cards, total, year, width):
    """All cards of the set, as many next to each other as fit, rows as even as possible."""
    fit = max(1, (width + 2) // (W + 2)); rows = math.ceil(len(cards) / fit); per = math.ceil(len(cards) / rows) if rows else 1; out = []; wide = per * (W + 2) - 2
    for i in range(0, len(cards), per):
        l = side_by_side([card(c, i + j + 1, len(cards), total, year) for j, c in enumerate(cards[i:i + per])]); pad = ' ' * ((wide - (len(cards[i:i + per]) * (W + 2) - 2)) // 2); out += [pad + x for x in l] + ['']
    return out, wide
