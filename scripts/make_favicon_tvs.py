"""Make the site icons from the six-TV logo (owner, 2026-12-09: "update the favicon", choosing "six TVs, two tiles when tiny").

The rainbow "as" lettering (scripts/make_favicon.py) is retired: the site's mark is now the six TVs - a s h / s t u - as in the
toolbar and on the business card. Small icons, where six letters would be dots, show "as" in white on the toolbar's dark;
large ones show all six.

  favicon.svg            "as" in white SF Pro on a rounded tile of the toolbar's dark (browsers draw this in the tab)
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

# the tab icon: "as", the name's first letters, white in the site's own type (SF Pro at 800, as the toolbar's words) on a rounded
# tile of the toolbar's dark (owner, 2026-12-09: two TVs, then one blue "a" TV, were not right at tab size; chose "as" white on dark from
# eight directions shown at real tab size). The letters are drawn as outlines, as an icon cannot load a font.
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.boundsPen import BoundsPen
_f = instancer.instantiateVariableFont(TTFont(os.path.join(ROOT, 'Fonts', 'subsetted', 'SF-Pro.woff2')), {'wght': 800, 'opsz': 28})
_gs, _cm, _hm, _upm = _f.getGlyphSet(), _f.getBestCmap(), _f['hmtx'], _f['head'].unitsPerEm
_track = -0.038 * _upm   # (a touch tighter, as the toolbar sets its words)
_paths, _x, _b = [], 0, [1e9, 1e9, -1e9, -1e9]
for _ch in 'as':
    _g = _cm[ord(_ch)]; _pen = SVGPathPen(_gs); _gs[_g].draw(_pen); _paths.append((_pen.getCommands(), _x))
    _bp = BoundsPen(_gs); _gs[_g].draw(_bp); _bb = _bp.bounds
    _b = [min(_b[0], _bb[0] + _x), min(_b[1], _bb[1]), max(_b[2], _bb[2] + _x), max(_b[3], _bb[3])]
    _x += _hm[_g][0] + _track
_k = 656 / _upm                      # the letters' size: 10.5px on a 16px tile
_w = (_b[2] - _b[0]) * _k
_ox = 500 - _w / 2 - _b[0] * _k      # centred across
_oy = 500 + (_b[3] + _b[1]) * _k / 2  # centred up and down (font y runs upward)
_letters = ''.join(f'<path transform="translate({_ox + dx * _k:.1f} {_oy:.1f}) scale({_k:.5f} {-_k:.5f})" d="{d}"/>' for d, dx in _paths)
TWO = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 1000"><rect width="1000" height="1000" rx="219" fill="#14161D"/>'
       '<g fill="#FFFFFF">' + _letters + '</g></svg>')
SIX = framed('0 0 4500 2950')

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
    small = [render(pg, TWO, s) for s in (16, 32, 48)]
    small[2].save(os.path.join(ROOT, 'favicon.ico'), sizes=[(16, 16), (32, 32), (48, 48)], append_images=small[:2])
    # large icons
    six_square = framed('0 -775 4500 4500')
    render(pg, six_square, 512).save(os.path.join(ROOT, 'favicon.png'))
    render(pg, six_square, 192).save(os.path.join(ROOT, 'favicon.webp'), quality=92)
    render(pg, six_square, 180, GROUND, .82).convert('RGB').save(os.path.join(ROOT, 'apple-touch-icon.png'))
    for s in (192, 512):
        render(pg, six_square, s, GROUND, .70).convert('RGB').save(os.path.join(ROOT, f'icon-{s}.png'))
    b.close()
print('icons written')
