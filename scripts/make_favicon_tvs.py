"""Make the site icons from the six-TV logo (owner, 2026-12-09: "update the favicon", choosing "six TVs, two tiles when tiny").

The rainbow "as" lettering (scripts/make_favicon.py) is retired: the site's mark is now the six TVs - a s h / s t u - as in the
toolbar and on the business card. Large icons show the logo whole; the tab icon (since 2026-12-13) its six colour blocks filling the square, no letters.

  favicon.svg            the logo's six colour blocks filling the square (browsers draw this in the tab)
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

_vb = [float(v) for v in re.search(r'viewBox="([^"]*)"', svg).group(1).split()]   # (the logo's own frame: since 2026-12-09 it leans and stands out past 0 0 4500 2950)
SIX = framed(' '.join(f'{v:g}' for v in _vb))
_side = max(_vb[2], _vb[3]); _sqvb = f'{_vb[0] - (_side - _vb[2]) / 2:g} {_vb[1] - (_side - _vb[3]) / 2:g} {_side:g} {_side:g}'   # (a square round it, the logo centred)


def tab_svg():
    """The tab icon: the logo's six colour blocks filling the square - owner, 2026-12-13, "make the favicon more visible from a
    distance": drawn as the logo (3:2) it filled only the middle two thirds of the tab's square and its letters were a blur.
    Drawn on the 16 px grid, every edge on a whole pixel: blocks 4 x 6 in the logo's dark outline, 1 px between, the plate
    16 x 15 standing on the bottom edge. No letters: at tab size they only muddied the colours (the large icons keep them)."""
    tiles = sorted((float(y), float(x), h) for x, y, h in re.findall(r'<rect class="hue"[^>]* x="([\d.]+)" y="([\d.]+)"[^>]*fill="(#[0-9A-Fa-f]{6})"', svg))
    rim = re.search(r'fill="(#[0-9A-Fa-f]{6})"', svg).group(1)
    out = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16"><title>ash stu</title><rect y="1" width="16" height="15" rx="1.6" fill="' + rim + '"/>'
    for k, t in enumerate(tiles):   # (in reading order, by where each block stands: a s h / s t u)
        out += f'<rect x="{1 + (k % 3) * 5}" y="{2 + (k // 3) * 7}" width="4" height="6" rx=".9" fill="{t[2]}"/>'
    return out + '</svg>'
TAB = tab_svg()

def render(page, markup, size, ground=None, inset=1.0):
    bg = ground or 'transparent'
    w = size * inset
    page.set_viewport_size({'width': size, 'height': size})
    page.set_content(f'<html><body style="margin:0;background:{bg};width:{size}px;height:{size}px;display:flex;align-items:center;justify-content:center">'
                     f'<div style="width:{w}px;height:{w}px;display:flex;align-items:center;justify-content:center">'
                     + markup.replace('<svg ', '<svg style="width:100%;height:100%" ', 1) + '</div></body></html>')
    page.wait_for_timeout(150)
    return Image.open(io.BytesIO(page.screenshot(omit_background=ground is None))).convert('RGBA')

# the tab icon: the logo's six blocks filling the square (see tab_svg; the blue star of 2026-12-09 retired 2026-12-13)
with open(os.path.join(ROOT, 'favicon.svg'), 'w', encoding='utf-8') as f:
    f.write(TAB)

with sync_playwright() as p:
    b = p.chromium.launch(executable_path='/usr/bin/google-chrome')
    pg = b.new_page(device_scale_factor=1)
    # tab icons: each size drawn at its own size
    six_square = framed(_sqvb)
    small = [render(pg, TAB, s) for s in (16, 32, 48)]   # (the tab icon at each size: its edges fall on whole pixels at 16, 32 and 48)
    small[2].save(os.path.join(ROOT, 'favicon.ico'), sizes=[(16, 16), (32, 32), (48, 48)], append_images=small[:2])
    # large icons
    render(pg, six_square, 512).save(os.path.join(ROOT, 'favicon.png'))
    render(pg, six_square, 192).save(os.path.join(ROOT, 'favicon.webp'), quality=92)
    render(pg, six_square, 180, GROUND, .82).convert('RGB').save(os.path.join(ROOT, 'apple-touch-icon.png'))
    for s in (192, 512):
        render(pg, six_square, s, GROUND, .70).convert('RGB').save(os.path.join(ROOT, f'icon-{s}.png'))
    b.close()
print('icons written')
