"""flash.py VIDEO...  - WCAG 2.3.1 "three flashes" check, counted per pixel so that ordinary movement is not mistaken for flashing.
For each pixel of a 96x54 copy of the frame: a transition is a swing of relative luminance of >= 0.10 from its last extreme,
where the darker of the two states is < 0.80. A flash is a pair of opposing transitions. A pixel is "over the limit" at a moment
if it has made more than three flashes (8 transitions) within the last second. The video fails if, at any moment, pixels over the
limit cover >= 2.8% of the frame (a quarter of a 10-degree field on a 1024x768 screen; counted anywhere, not only contiguous,
which errs on the safe side). The same is done for saturated red (R/(R+G+B) >= 0.8, swing of (R-G-B)*320 > 20).
Also printed: the busiest second for the most active 2.8% of the frame, in flashes per second."""
import sys, cv2, numpy as np
W, H, AREA, K = 96, 54, 0.028, 8

def lin(c):
    c = c / 255.0
    return np.where(c <= 0.03928, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)

class Track:
    def __init__(self, thr, dark_limit=None):
        self.thr, self.dark = thr, dark_limit
        self.s = np.zeros((H, W), np.int8); self.mx = None; self.mn = None
        self.t = np.full((K, H, W), -1e9, np.float32)   # times of each pixel's last K transitions (oldest first)
        self.worst_area = 0.0; self.worst_when = 0.0; self.peak_rate = 0.0; self.peak_when = 0.0
    def step(self, v, now):
        if self.mx is None: self.mx = v.copy(); self.mn = v.copy(); return
        self.mx = np.maximum(self.mx, v); self.mn = np.minimum(self.mn, v)
        okd = (v < self.dark) if self.dark else True; oku = (self.mn < self.dark) if self.dark else True
        down = (self.s >= 0) & (self.mx - v >= self.thr) & okd
        up = (self.s <= 0) & (v - self.mn >= self.thr) & oku & ~down
        tr = up | down
        if tr.any():
            self.t[:-1][:, tr] = self.t[1:][:, tr]; self.t[-1][tr] = now
            self.s[down] = -1; self.s[up] = 1
            self.mx = np.where(tr, v, self.mx); self.mn = np.where(tr, v, self.mn)
        over = (now - self.t[0]) <= 1.0                       # 8 transitions inside one second = more than 3 flashes
        a = float(over.mean())
        if a > self.worst_area: self.worst_area, self.worst_when = a, now
        cnt = ((now - self.t) <= 1.0).sum(0) / 2.0            # flashes in the last second, per pixel
        rate = float(np.quantile(cnt, 1 - AREA))              # what the most active 2.8% of the frame is doing
        if rate > self.peak_rate: self.peak_rate, self.peak_when = rate, now

def analyse(path):
    cap = cv2.VideoCapture(path); fps = cap.get(cv2.CAP_PROP_FPS) or 30
    g = Track(0.10, 0.80); r = Track(20.0); i = 0
    while True:
        ok, fr = cap.read()
        if not ok: break
        fr = cv2.resize(fr, (W, H), interpolation=cv2.INTER_AREA).astype(np.float32)
        B, G, R = fr[..., 0], fr[..., 1], fr[..., 2]
        L = 0.2126 * lin(R) + 0.7152 * lin(G) + 0.0722 * lin(B)
        sat = R / (R + G + B + 1e-6) >= 0.8
        red = np.where(sat, (R - G - B) / 255.0 * 320.0, 0.0)
        now = i / fps; g.step(L, now); r.step(red, now); i += 1
    fail = g.worst_area >= AREA or r.worst_area >= AREA
    print(f'{path.split("/")[-1][:34]:34s} {i / fps:6.1f}s | luminance: busiest 2.8% of frame peaks at {g.peak_rate:.1f} flashes/s (at {g.peak_when:.1f}s); '
          f'area over the limit {g.worst_area * 100:.1f}% (at {g.worst_when:.1f}s) | red: peak {r.peak_rate:.1f}/s, area over {r.worst_area * 100:.1f}% | {"FAIL" if fail else "pass"}')

for p in sys.argv[1:]:
    analyse(p)
