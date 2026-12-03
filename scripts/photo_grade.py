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
