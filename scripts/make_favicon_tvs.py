"""Make the site icons from the six-TV logo (owner, 2026-12-09: "update the favicon", choosing "six TVs, two tiles when tiny").

The rainbow "as" lettering (scripts/make_favicon.py) is retired: the site's mark is now the six TVs - a s h / s t u - as in the
toolbar and on the business card. Small icons, where six letters would be dots, show one of the site's stars, in blue;
large ones show all six.

  favicon.svg            one of the site's hand-drawn stars, in the logo's blue (browsers draw this in the tab)
  favicon.ico            the same, drawn at 16, 32 and 48 px each
  favicon.png (512)      all six TVs, transparent ground
  favicon.webp (192)     all six TVs, transparent ground
  apple-touch-icon.png   all six TVs on the toolbar's dark ground, 180 px, square and opaque (iOS adds its own corners)
  icon-192.png / -512    all six TVs on the dark ground, inside the middle 70% (maskable: Android may crop to a circle)

Needs playwright (Chrome) and pillow. Run from anywhere: python3 scripts/make_favicon_tvs.py
"""
import io, os, re
from playwright.sync_api import sync_playwright
from PIL import Image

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

# the tab icon: one of the site's own hand-drawn stars - the first design on Images/chalk-stars.webp - in the logo's yellow
# (owner, 2026-12-09, after two TVs, one blue "a" TV and a white "as" on dark - "literally the adult swim logo" - chose "neon star").
# Its line is drawn thicker than on the page, or at tab size it would be thinner than a pixel.
import base64
from PIL import ImageFilter
_sheet = Image.open(os.path.join(ROOT, 'Images', 'chalk-stars.webp')).convert('RGBA')
_cell = _sheet.width // 3
_a = _sheet.crop((0, 0, _cell, _cell)).getchannel('A')
_a = _a.crop(_a.getbbox())
_side = max(_a.size); _pad = round(_side * .09)
_sq = Image.new('L', (_side + 2 * _pad, _side + 2 * _pad), 0); _sq.paste(_a, ((_sq.width - _a.width) // 2, (_sq.height - _a.height) // 2))
_sq = _sq.filter(ImageFilter.MaxFilter(25))   # (the line about a tenth of the star's width, as in the mock-up chosen)
STAR_YELLOW = (0, 157, 220)   # the logo's blue (owner, 2026-12-09: the yellow was "hard to see on the white back"; blue keeps 3:1 or better on white and dark tabs alike)
def star(size):
    m = _sq.resize((size, size), Image.LANCZOS)
    im = Image.new('RGBA', (size, size), STAR_YELLOW + (0,)); im.putalpha(m); return im
_png = io.BytesIO(); star(256).save(_png, 'PNG', optimize=True)
TWO = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 256"><image width="256" height="256" href="data:image/png;base64,'
       + base64.b64encode(_png.getvalue()).decode() + '"/></svg>')
_vb = [float(v) for v in re.search(r'viewBox="([^"]*)"', svg).group(1).split()]   # (the logo's own frame: since 2026-12-09 it leans and stands out past 0 0 4500 2950)
SIX = framed(' '.join(f'{v:g}' for v in _vb))
_side = max(_vb[2], _vb[3]); _sqvb = f'{_vb[0] - (_side - _vb[2]) / 2:g} {_vb[1] - (_side - _vb[3]) / 2:g} {_side:g} {_side:g}'   # (a square round it, the logo centred)

with open(os.path.join(ROOT, 'favicon.svg'), 'w', encoding='utf-8') as f:
    f.write(TWO)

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
    small = [star(s) for s in (16, 32, 48)]
    small[2].save(os.path.join(ROOT, 'favicon.ico'), sizes=[(16, 16), (32, 32), (48, 48)], append_images=small[:2])
    # large icons
    six_square = framed(_sqvb)
    render(pg, six_square, 512).save(os.path.join(ROOT, 'favicon.png'))
    render(pg, six_square, 192).save(os.path.join(ROOT, 'favicon.webp'), quality=92)
    render(pg, six_square, 180, GROUND, .82).convert('RGB').save(os.path.join(ROOT, 'apple-touch-icon.png'))
    for s in (192, 512):
        render(pg, six_square, s, GROUND, .70).convert('RGB').save(os.path.join(ROOT, f'icon-{s}.png'))
    b.close()
print('icons written')
