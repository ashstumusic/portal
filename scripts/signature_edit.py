#!/usr/bin/env python3
"""The owner's changes to the traced signature, 2026-12-03, made again from the tracing as it was
('Unpublished assets/signature (traced, before 2026-12-03 edits).svg'), so rerunning gives the same file.

  "make the S, the first letter of my last name, of my signature be more vertically condensed. and dot the I in my
   last name", then "make the s even vertically more condensed. and widen the top loop of the f a tad, just enough so
   that theres an actual visible hole in the loop".

1. The S of Stubblefield is squeezed toward the line the name is written on (y = PIV): every point left of x = 286
   keeps K of its distance from that line; between 286 and 306 the squeeze fades out, so the S still runs unbroken
   into the t and the long stroke over the name.
2. A dot over the i of "field".
3. (The f was given a looped top for an hour; undone at the owner's word. The f is as traced.)
The file stays one path of M / C / Z commands, filled even-odd: the PDF copy of the promise draws it from those.
"""
import os, re, math
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'Unpublished assets', 'signature (traced, before 2026-12-03 edits).svg')
K, PIV = 0.58, 58.0

def arc(cx, cy, rx, ry, a0, a1, n):
    """Cubic segments round an ellipse from angle a0 to a1 (degrees, y downward), as 'C...' text; and its first point."""
    out = []; step = (a1 - a0) / n
    P = lambda t: (cx + rx * math.cos(t), cy + ry * math.sin(t)); T = lambda t: (-rx * math.sin(t), ry * math.cos(t))
    for i in range(n):
        t0, t1 = math.radians(a0 + i * step), math.radians(a0 + (i + 1) * step); k = 4 / 3 * math.tan((t1 - t0) / 4)
        p0, p1 = P(t0), P(t1); d0, d1 = T(t0), T(t1)
        out.append('C%.2f %.2f %.2f %.2f %.2f %.2f' % (p0[0] + k * d0[0], p0[1] + k * d0[1], p1[0] - k * d1[0], p1[1] - k * d1[1], p1[0], p1[1]))
    return ''.join(out), P(math.radians(a0))

s = open(SRC).read()
m = re.search(r' d="([^"]+)"', s); d = m.group(1)

# 3 was a loop with a hole in place of the f's top bump. Taken out the same day (owner: "the recent changes made it
# look wierd, id rather go back to how it was"): the f is the tracing's own again.

# 1
def w(x):
    if x < 246: return 0.0
    if x <= 286: return 1.0
    if x >= 306: return 0.0
    t = (x - 286) / 20.0; return 1 - t * t * (3 - 2 * t)
def squeeze(mm):
    x, y = float(mm.group(1)), float(mm.group(2)); return '%.2f %.2f' % (x, PIV + (y - PIV) * (1 - (1 - K) * w(x)))
d = re.sub(r'(-?\d+\.?\d*) (-?\d+\.?\d*)', squeeze, d)

# 2
dot, d0 = arc(470.6, 71.6, 3.0, 2.8, 0, 360, 4)
d += 'M%.2f %.2f' % d0 + dot + 'Z'

open(os.path.join(ROOT, 'Images', 'signature.svg'), 'w').write(s[:m.start(1)] + d + s[m.end(1):])
print('signature written:', len(d), 'characters of path')
