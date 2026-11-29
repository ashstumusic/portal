"""The quote's flourishes and quote marks as still, solid ink (owner, 2026-11-28: "make this be totally still. still handdrawn
where necessary, but not chalky and just a solid stroke of a high quality typography tool"). The same hand-drawn designs as
make_chalk_flourish.py and make_chalk_quotes.py, read from them, but drawn once, as a pen draws: each stroke one filled outline
whose width swells and thins with the pen's pressure, round at its ends; the scrolls close on a ball, the drops hang full.
Writes Images/ink-flourish-top.svg, ink-flourish-bottom.svg, ink-quote-open.svg, ink-quote-close.svg (black, used as stencils).
  python3 scripts/make_ink_ornaments.py"""
import math, os, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); IMG = os.path.join(HERE, '..', 'Images')

def load(name, upto):
    src = open(os.path.join(HERE, name)).read(); ns = {'__file__': os.path.join(HERE, name)}
    exec(src[:src.index(upto)], ns); return ns

def outline(pts, half, cap=True):
    """A stroke as one closed outline: pts (n, 2), half-widths (n,)."""
    pts = np.asarray(pts, float); n = len(pts)
    d = np.gradient(pts, axis=0); d /= np.maximum(np.linalg.norm(d, axis=1)[:, None], 1e-9)
    nrm = np.stack([-d[:, 1], d[:, 0]], 1)
    L = pts + nrm * half[:, None]; R = pts - nrm * half[:, None]
    def arc(c, a0, r, sweep):
        return [c + r * np.array([math.cos(a0 + sweep * k / 12), math.sin(a0 + sweep * k / 12)]) for k in range(1, 12)]
    e = math.atan2(nrm[-1][1], nrm[-1][0]); s = math.atan2(-nrm[0][1], -nrm[0][0])
    poly = list(L) + (arc(pts[-1], e, half[-1], -math.pi) if cap else []) + list(R[::-1]) + (arc(pts[0], s, half[0], -math.pi) if cap else [])
    return 'M' + ' L'.join(f'{x:.2f} {y:.2f}' for x, y in poly) + 'Z'

def circle(c, r): return f'M{c[0] - r:.2f} {c[1]:.2f}a{r:.2f} {r:.2f} 0 1 0 {2 * r:.2f} 0a{r:.2f} {r:.2f} 0 1 0 {-2 * r:.2f} 0Z'

def resample(pts, step):
    pts = np.asarray(pts, float); seg = np.r_[0, np.cumsum(np.hypot(*np.diff(pts, axis=0).T))]
    n = max(len(pts), int(seg[-1] / step) + 2); u = np.linspace(0, seg[-1], n)
    return np.stack([np.interp(u, seg, pts[:, 0]), np.interp(u, seg, pts[:, 1])], 1)

def svg(w, h, paths, path):
    open(path, 'w').write(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}"><path fill="#000" fill-rule="nonzero" d="{"".join(paths)}"/></svg>\n')

# ── the flourishes ──
F = load('make_chalk_flourish.py', 'def draw(')
CW, CH = 1500, 400; scale = min(CW * .47 / 1.4, CH * .47 / .47); cx, cy = CW / 2, CH / 2
for flip, name in ((False, 'top'), (True, 'bottom')):
    paths = []
    for pts, kind, weight in F['half'](1) + F['half'](-1) + F['centre'](flip):
        pts = np.array(pts, float)
        if flip: pts[:, 1] *= -1
        pts = np.stack([cx + pts[:, 0] * scale, cy + pts[:, 1] * scale], 1)
        width = scale * .0135 * weight   # (a finer pen than the chalk's, so the flourish frames the words without outweighing them)
        if kind == 'ball': paths.append(circle(pts[0], width * 1.5)); continue
        pts = resample(pts, 1.5); n = len(pts); t = np.linspace(0, 1, n)
        if kind.startswith('iron'):
            p = np.minimum(1, .45 + t * 9) * (.82 + .22 * np.sin(np.pi * np.minimum(1, t / .55))) * (1 - .32 * np.maximum(0, (t - .55) / .45))
        else:   # a drop: from a point to its full belly
            p = .15 + 1.75 * t ** 1.5
        paths.append(outline(pts, width * p))
        if kind == 'iron+ball': paths.append(circle(pts[-1], width * 1.55))
        if kind == 'drop': paths.append(circle(pts[-1], width * 1.9))
    svg(CW, CH, paths, os.path.join(IMG, f'ink-flourish-{name}.svg'))

# ── the quote marks ──
Q = load('make_chalk_quotes.py', 'def draw(')
C = 384; qs = C * .44; qc = C / 2; qw = (C / 192) * 5.2
for d, name in zip(Q['DESIGNS'], ('open', 'close')):
    paths = []
    for pts, kind in d:
        pts = np.array(pts, float); pts = np.stack([qc + pts[:, 0] * qs, qc + pts[:, 1] * qs], 1)
        pts = resample(pts, 1.0); t = np.linspace(0, 1, len(pts))
        p = (.45 + .55 * t ** .8) if kind == 'grow' else (1 - .6 * t ** 1.2)
        paths.append(outline(pts, qw * p))
    svg(C, C, paths, os.path.join(IMG, f'ink-quote-{name}.svg'))
print('wrote', sorted(f for f in os.listdir(IMG) if f.startswith('ink-')))
