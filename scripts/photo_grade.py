"""Light and colour helpers for the site's photos (used by scripts/match_photos.py and scripts/stage_photos.py).
Worked in Lab (lightness, green-red, blue-yellow). Needs OpenCV (python3-opencv) and Pillow."""
import numpy as np, cv2
from PIL import Image
def lab(im): return cv2.cvtColor(np.asarray(im.convert('RGB')), cv2.COLOR_RGB2LAB).astype(np.float32)
def rgb(o): return Image.fromarray(cv2.cvtColor(np.clip(o,0,255).astype(np.uint8), cv2.COLOR_LAB2RGB))
def natural(im, g=1.14, sat=0.96):
    """A tad less lit: mid-tones and highlights eased down (a gamma on lightness), colour a touch quieter."""
    o=lab(im); L=o[...,0]/255.0; o[...,0]=255.0*np.power(L,g)
    o[...,1]=128+(o[...,1]-128)*sat; o[...,2]=128+(o[...,2]-128)*sat; return rgb(o)
def match(im, ref, k=0.85, src_box=None, ref_box=None, kL=None):
    """im given ref's light and colour on the whole (each Lab channel's average and spread), k of the way."""
    a=lab(im); b=lab(ref); o=a.copy()
    sa=a if src_box is None else a[src_box[1]:src_box[3], src_box[0]:src_box[2]]
    sb=b if ref_box is None else b[ref_box[1]:ref_box[3], ref_box[0]:ref_box[2]]
    for c in range(3):
        kk=(kL if (c==0 and kL is not None) else k)
        s=float(np.clip(sb[...,c].std()/max(sa[...,c].std(),1e-3),0.6,1.6))
        t=(a[...,c]-sa[...,c].mean())*s+sb[...,c].mean()
        o[...,c]=a[...,c]+kk*(t-a[...,c])
    return rgb(o)
def match_hist(im, ref, k=0.85, src_box=None, ref_box=None, kc=None):
    """As match, but the light is matched tone by tone (the spread of lightness in ref's box given to im's), smoothed."""
    a=lab(im); b=lab(ref); o=a.copy(); kc=k if kc is None else kc
    cut=lambda x,bx: x if bx is None else x[bx[1]:bx[3], bx[0]:bx[2]]
    sa,sb=cut(a,src_box),cut(b,ref_box)
    x=np.clip(sa[...,0],0,255).astype(np.uint8); y=np.clip(sb[...,0],0,255).astype(np.uint8)
    hx=np.cumsum(np.bincount(x.ravel(),minlength=256))/x.size; hy=np.cumsum(np.bincount(y.ravel(),minlength=256))/y.size
    lut=np.convolve(np.pad(np.interp(hx,hy,np.arange(256)),12,mode='edge'),np.ones(25)/25,mode='valid')
    L=np.clip(a[...,0],0,255); o[...,0]=L+k*(lut[L.astype(np.uint8)]-L)
    for c in (1,2):
        s=float(np.clip(sb[...,c].std()/max(sa[...,c].std(),1e-3),0.6,1.6)); t=(a[...,c]-sa[...,c].mean())*s+sb[...,c].mean(); o[...,c]=a[...,c]+kc*(t-a[...,c])
    return rgb(o)
def warm(im, da=0.0, db=0.0, lit=None):
    """The colour balance moved: da toward red (+) or green (-), db toward yellow (+) or blue (-). With lit=(lo, hi) only
    what is lit is moved - nothing below lightness lo, all of it above hi - so black stays black."""
    o=lab(im); w=1.0 if lit is None else np.clip((o[...,0]-lit[0])/float(lit[1]-lit[0]),0,1)
    o[...,1]+=da*w; o[...,2]+=db*w; return rgb(o)
def stage_light(im, toe=8.0, gamma=1.16, gain=1.10, da=7.0, db=5.0, centre=(0.47, 0.52), seed=7, lamp=None, out=()):
    """A dim stage frame given a single warm key light and a dark room, as Keyboard-1 has - smoothly. Worked in floating
    point from start to finish with only smooth curves (no tone-by-tone matching, which is what broke the dark into bands).
    - the murk below `toe` falls away toward black;
    - a gamma deepens the shadows on him and a small gain holds the highlights (contrast as a key light gives it,
      rather than an even lift, which looked flat and over-lit);
    - the light falls off away from `centre` (fractions of the frame), as one lamp's does;
    - the lit parts move toward the red-amber of Keyboard-1's light - not where the picture is strongly blue, so a
      blue lamp stays blue;
    - a whisper of noise before rounding to 8 bits, so the soft falloff cannot step."""
    f = np.asarray(im.convert('RGB')).astype(np.float32) / 255.0
    o = cv2.cvtColor(f, cv2.COLOR_RGB2LAB)                      # L 0..100, a/b in real units
    L = o[..., 0]; h, w_ = L.shape
    yy, xx = np.mgrid[0:h, 0:w_].astype(np.float32)
    d = np.sqrt(np.square((xx / w_ - centre[0]) / 0.62) + np.square((yy / h - centre[1]) / 0.70))
    fall = 1.0 - 0.38 * np.clip((d - 0.45) / 0.75, 0, 1) ** 2 * (3 - 2 * np.clip((d - 0.45) / 0.75, 0, 1))   # 1 on him, .62 in the corners
    # (owner, 2026-12-03: "remove the blue light from the image" - lamp=(x, y, r0, r1) in pixels: the lamp behind him is
    #  put out, wholly within r0 and fading to nothing by r1, and the blue it threw - the rim on his hair, the sheen on
    #  the keyboard and stool - is taken back to neutral and dimmed a little, so one warm light is all that is left)
    out_ = np.ones_like(L)
    if lamp is not None:
        q = np.clip((np.sqrt(np.square(xx - lamp[0]) + np.square(yy - lamp[1])) - lamp[2]) / float(lamp[3] - lamp[2]), 0, 1)
        out_ = q * q * (3 - 2 * q)
        spill = np.clip((-o[..., 2] - 5.0) / 14.0, 0, 1)
        o[..., 1] *= (1 - spill); o[..., 2] *= (1 - spill); out_ = out_ * (1 - 0.3 * spill)
    # (owner, 2026-12-03: "remove the exit sign from keyboard-2" - out: more spots (x, y, r0, r1) put out the same way)
    for x_, y_, r0, r1 in out:
        q = np.clip((np.sqrt(np.square(xx - x_) + np.square(yy - y_)) - r0) / float(r1 - r0), 0, 1); out_ = out_ * (q * q * (3 - 2 * q))
    k = 1.0 - np.exp(-np.square(L / toe))                        # 0 in the murk, 1 once lit; smooth
    L2 = 100.0 * np.power(np.clip(L, 0, 100) / 100.0, gamma) * gain * k * fall * out_
    L2 = np.where(L2 > 72, 72 + (L2 - 72) / (1 + (L2 - 72) / 28.0), L2)   # soft shoulder: highlights never clip
    r = np.where(L > 0.5, L2 / np.maximum(L, 0.5), 0.0)          # colour falls with the light, so black is neutral black
    blue = np.clip((-o[..., 2] - 18.0) / 22.0, 0, 1)            # 0 for skin and cloth, 1 for the lamp's blue
    wt = np.clip((L2 - 8.0) / 26.0, 0, 1) * (1 - blue)
    o[..., 1] = o[..., 1] * np.minimum(r, 1.15) + da * wt
    o[..., 2] = o[..., 2] * np.minimum(r, 1.15) + db * wt
    o[..., 0] = L2
    out = np.clip(cv2.cvtColor(o, cv2.COLOR_LAB2RGB), 0, 1) * 255.0
    out += np.random.default_rng(seed).uniform(-0.5, 0.5, out.shape).astype(np.float32)
    return Image.fromarray(np.clip(np.rint(out), 0, 255).astype(np.uint8))
