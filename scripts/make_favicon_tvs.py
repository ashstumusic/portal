"""Make the site icons from the six-TV logo (owner, 2026-12-09: "update the favicon", choosing "six TVs, two tiles when tiny").

The rainbow "as" lettering (scripts/make_favicon.py) is retired: the site's mark is now the six TVs - a s h / s t u - as in the
toolbar and on the business card. Every icon shows all six blocks (since 2026-12-13 the tab icon too: the blue star is retired).

  favicon.svg            the logo, centred in a square, transparent (browsers draw this in the tab)
  favicon.ico            the same, drawn at 16, 32 and 48 px each
  favicon.png (512)      all six TVs, transparent ground
  favicon.webp (192)     all six TVs, transparent ground
  apple-touch-icon.png   all six TVs on the toolbar's dark ground, 180 px, square and opaque (iOS adds its own corners)
  icon-192.png / -512    all six TVs on the dark ground, inside the middle 70% (maskable: Android may crop to a circle)

Needs playwright (Chrome) and pillow. Run from anywhere: python3 scripts/make_favicon_tvs.py
"""
import io, os, re
from playwright.sync_api import sync_playwright
from PIL import Image, ImageDraw

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
SRC = os.path.join(ROOT, 'Images', 'embedded', 'ash-stu-logo.svg')
GROUND = '#14161D'   # the toolbar's own dark

svg = open(SRC, encoding='utf-8').read()
# the TVs' static (unseen in the logo: opacity 0) and its picture pattern are dropped - they made the file 30 KB
svg = re.sub(r'<pattern id="noise".*?</pattern>', '', svg, flags=re.S)
svg = re.sub(r'<g class="snow".*?</g>', '', svg, flags=re.S)
svg = re.sub(r'<clipPath id="sc\d+">.*?</clipPath>', '', svg, flags=re.S)
svg = re.sub(r'<pattern id="lines".*?</pattern>', '', svg, flags=re.S)
svg = re.sub(r'\swidth="[\d.]+"\sheight="[\d.]+"', '', svg, count=1)   # (sized by whoever draws it)

def framed(view):
    return re.sub(r'viewBox="[^"]*"', f'viewBox="{view}"', svg, count=1)

_vb = [float(v) for v in re.search(r'viewBox="([^"]*)"', svg).group(1).split()]   # (the logo's own frame: since 2026-12-09 it leans and stands out past 0 0 4500 2950)
SIX = framed(' '.join(f'{v:g}' for v in _vb))
_side = max(_vb[2], _vb[3]); _sqvb = f'{_vb[0] - (_side - _vb[2]) / 2:g} {_vb[1] - (_side - _vb[3]) / 2:g} {_side:g} {_side:g}'   # (a square round it, the logo centred)

# the tab icon: the corporate logo itself, six blocks, centred in a square (owner, 2026-12-13: "make a favicon", after the
# logo replaced the hand-drawn name everywhere but the hero; the blue star of 2026-12-09 retired)
with open(os.path.join(ROOT, 'favicon.svg'), 'w', encoding='utf-8') as f:
    f.write(framed(_sqvb))

def px16():
    """The logo at 16 px, drawn pixel by pixel: the six colour blocks, 4 px each, in the logo's dark outline, 1 px between
    (16 x 11, centred; its outer corners cut). The letters cannot be drawn at this size; from 32 px they are."""
    tiles = sorted((float(y), float(x), h) for x, y, h in re.findall(r'<rect class="hue"[^>]* x="([\d.]+)" y="([\d.]+)"[^>]*fill="(#[0-9A-Fa-f]{6})"', svg))
    hues = [t[2] for t in tiles]   # (in reading order, by where each block stands: a s h / s t u)
    rim = re.search(r'fill="(#[0-9A-Fa-f]{6})"', svg).group(1)
    im = Image.new('RGBA', (16, 16), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rectangle([0, 3, 15, 13], fill=rim)
    for x, y in ((0, 3), (15, 3), (0, 13), (15, 13)): im.putpixel((x, y), (0, 0, 0, 0))
    for k in range(6):
        x, y = 1 + (k % 3) * 5, 4 + (k // 3) * 5
        d.rectangle([x, y, x + 3, y + 3], fill=hues[k])
    return im

def render(page, markup, size, ground=None, inset=1.0):
    bg = ground or 'transparent'
    w = size * inset
    page.set_viewport_size({'width': size, 'height': size})
    page.set_content(f'<html><body style="margin:0;background:{bg};width:{size}px;height:{size}px;display:flex;align-items:center;justify-content:center">'
                     f'<div style="width:{w}px;height:{w}px;display:flex;align-items:center;justify-content:center">'
                     + markup.replace('<svg ', '<svg style="width:100%;height:100%" ', 1) + '</div></body></html>')
    page.wait_for_timeout(150)
    return Image.open(io.BytesIO(page.screenshot(omit_background=ground is None))).convert('RGBA')

with sync_playwright() as p:
    b = p.chromium.launch(executable_path='/usr/bin/google-chrome')
    pg = b.new_page(device_scale_factor=1)
    # tab icons: each size drawn at its own size
    six_square = framed(_sqvb)
    small = [px16()] + [render(pg, six_square, s) for s in (32, 48)]   # (16 px by hand: drawn down from the logo it was a blur)
    small[2].save(os.path.join(ROOT, 'favicon.ico'), sizes=[(16, 16), (32, 32), (48, 48)], append_images=small[:2])
    # large icons
    render(pg, six_square, 512).save(os.path.join(ROOT, 'favicon.png'))
    render(pg, six_square, 192).save(os.path.join(ROOT, 'favicon.webp'), quality=92)
    render(pg, six_square, 180, GROUND, .82).convert('RGB').save(os.path.join(ROOT, 'apple-touch-icon.png'))
    for s in (192, 512):
        render(pg, six_square, s, GROUND, .70).convert('RGB').save(os.path.join(ROOT, f'icon-{s}.png'))
    b.close()
print('icons written')
