"""Make the site icon: "as" - the name's first two letters, both lowercase, as an element's symbol on its tile (owner,
2026-11-28: "make the favicon be As ... like an element. with the stripes"; "make both favicon letters be lowercase").
The letters are Righteous (a 70s face whose a reads plainly; drawn as vector outlines so no font is needed), set at the font's own
spacing, and coloured as the old rainbow Apple was but upright: six flat bands side by side across the pair, hard edges,
no gradient, in bold retro tones of the site's own. A rounded tile of the toolbar's grey glass (made solid: an icon cannot see through), its sheen, fine white ring
and brighter top edge as the toolbar buttons have.

Writes favicon.svg, favicon.ico (16/32/48, each drawn at its size), favicon.png (512) / .webp (192), apple-touch-icon.png
(180, square, opaque), icon-192.png and icon-512.png (letters inside the middle 80%, for maskable icons).
Needs fonttools, playwright (Chrome) and pillow.
"""
import io, os
from fontTools.ttLib import TTFont
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.boundsPen import BoundsPen
from playwright.sync_api import sync_playwright
from PIL import Image
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
TILE = '#FFFFFF'   # (white, with a black outline round the letters: owner, 2026-11-28; was the toolbar's glass grey)
OUTLINE = '#111111'   # (the toolbar's glass, made solid: its buttons' white 10% over the bar's rgb(20 22 29) - owner, 2026-11-28)
BANDS = ('#61BB46', '#FDB827', '#F5821F', '#E03A3E', '#963D97', '#009DDC')   # leaf, sunflower, tangerine, brick, plum, cerulean
# (the wordmark's own lettering, Boiled Pasta, so the icon looks like the name: owner, 2026-11-28, "make the favicon look more like this")
font = TTFont(os.path.join(ROOT, 'Fonts', 'xperimental', 'Boiled-Pasta.ttf')); gs = font.getGlyphSet(); cmap = font.getBestCmap()
hmtx = font['hmtx']
# the pair, set at the font's own advance: one path, in font units (y up)
parts, x, bounds = [], 0, [1e9, 1e9, -1e9, -1e9]
for ch in 'as':
    g = cmap[ord(ch)]
    pen = SVGPathPen(gs); gs[g].draw(pen)
    parts.append((pen.getCommands(), x))
    bp = BoundsPen(gs); gs[g].draw(bp); b = bp.bounds
    bounds = [min(bounds[0], b[0] + x), min(bounds[1], b[1]), max(bounds[2], b[2] + x), max(bounds[3], b[3])]
    x += hmtx[g][0]
GX0, GY0, GX1, GY1 = bounds

def icon(size=780, radius=200, edge=True, bold=0, animate=False, full=False):
    """size: the pair's width in the 1000-unit square. radius: tile corner (0 = square, full bleed)."""
    k = min(size / (GX1 - GX0), size * .9 / (GY1 - GY0))
    if full:   # (edge to edge: the pair and its black outline fill the tile's width, a hair's margin left - owner, 2026-11-28)
        k = (992 - bold) / ((GX1 - GX0) + .09 * (GY1 - GY0))
    w, h = (GX1 - GX0) * k, (GY1 - GY0) * k
    tx = 500 - (GX0 + GX1) / 2 * k; ty = 500 + (GY0 + GY1) / 2 * k
    x0 = 500 - w / 2
    # as the name: hard upright stripes of the retro colours, six across the pair
    # as the name: the retro spectrum as one smooth gradient, a whole spectrum across the pair; in the SVG it scrolls
    # sideways one spectrum every 9 s, as the name does (browsers that animate SVG icons play it; the rest show it still)
    grad = ('<linearGradient id="gr" gradientUnits="userSpaceOnUse" spreadMethod="repeat" x1="%.1f" y1="500" x2="%.1f" y2="500">' % (x0, x0 + w)
            + ''.join('<stop offset="%.3f" stop-color="%s"/>' % (i / len(BANDS), c) for i, c in enumerate(BANDS)) + '<stop offset="1" stop-color="%s"/>' % BANDS[0]
            + ('<animateTransform attributeName="gradientTransform" type="translate" from="0 0" to="%.1f 0" dur="9s" repeatCount="indefinite"/>' % w if animate else '')
            + '</linearGradient>')
    off = h * .045   # the wordmark's red shadow, down and to the right (3px at its 128px letters)
    # (a clip path takes shapes only, not a group: each letter carries the whole placement itself)
    # (a mask, not a clip: the letters can be drawn heavier - bold, in tile units - so they still read as a tab icon)
    def mask(mid, dx0, dy0):
        return ('<mask id="%s" maskUnits="userSpaceOnUse" x="0" y="0" width="1000" height="1000">' % mid + ''.join('<path d="%s" transform="translate(%.1f %.1f) scale(%.4f -%.4f) translate(%d 0)" fill="#fff" stroke="#fff" stroke-width="%.1f" stroke-linejoin="round"/>' % (d, tx + dx0, ty + dy0, k, k, dx, bold / k) for d, dx in parts) + '</mask>')
    clip = mask('as', 0, 0) + grad
    # the black outline: the same letters drawn heavier, behind the coloured ones (about 4.5% of the letters' height each side)
    ow = h * .09 + bold
    clip += ('<mask id="ol" maskUnits="userSpaceOnUse" x="0" y="0" width="1000" height="1000">' + ''.join('<path d="%s" transform="translate(%.1f %.1f) scale(%.4f -%.4f) translate(%d 0)" fill="#fff" stroke="#fff" stroke-width="%.1f" stroke-linejoin="round"/>' % (d, tx, ty, k, k, dx, ow / k) for d, dx in parts) + '</mask>')
    # the glass: the grey, a soft sheen falling from the top, the toolbar buttons' fine white ring and brighter top edge
    sheen = '<linearGradient id="sh" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fff" stop-opacity="0"/><stop offset=".55" stop-color="#fff" stop-opacity="0"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>'
    tile = '<rect width="1000" height="1000" rx="%d" fill="%s"/><rect width="1000" height="1000" rx="%d" fill="url(#sh)"/>' % (radius, TILE, radius)
    if edge and radius:
        tile += '<rect x="7" y="7" width="986" height="986" rx="%d" fill="none" stroke="#000" stroke-opacity=".14" stroke-width="14"/>' % (radius - 7)
    return '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 1000"><defs>' + clip + sheen + '</defs>' + tile + '<rect width="1000" height="1000" fill="%s" mask="url(#ol)"/><rect width="1000" height="1000" fill="url(#gr)" mask="url(#as)"/></svg>' % OUTLINE

with sync_playwright() as p:
    br = p.chromium.launch(channel="chrome")
    def shot(svg, px):
        pg = br.new_page(viewport={"width": px, "height": px})
        pg.set_content("<!doctype html><html><body style='margin:0;background:transparent'>" + svg.replace("<svg ", "<svg width='%d' height='%d' style='display:block' " % (px, px)) + "</body></html>")
        im = Image.open(io.BytesIO(pg.screenshot(omit_background=True, clip={"x": 0, "y": 0, "width": px, "height": px}))).convert("RGBA"); pg.close(); return im
    out = lambda n: os.path.join(ROOT, n)
    open(out('favicon.svg'), 'w', encoding='utf-8').write(icon(animate=True, full=True, radius=0, edge=False))
    small = [shot(icon(full=True, radius=0, edge=False, bold=14), s) for s in (16, 32, 48)]   # tab sizes: the letters edge to edge and heavier, no ring (owner, 2026-11-28: "more visible from a distance")
    small[-1].save(out('favicon.ico'), format='ICO', append_images=small[:-1], sizes=[(48, 48), (32, 32), (16, 16)])
    shot(icon(full=True, radius=0, edge=False), 512).save(out('favicon.png'), optimize=True)
    shot(icon(full=True, radius=0, edge=False), 192).save(out('favicon.webp'), 'WEBP', lossless=True, method=6)
    shot(icon(full=True, radius=0, edge=False), 180).convert('RGB').save(out('apple-touch-icon.png'), optimize=True)
    # the email signature's tile (shown at 72px, drawn at 144 for sharp screens): the glass with its ring, letters a little larger
    shot(icon(size=840, bold=6), 144).save(out('Images/email/as-tile.png'), optimize=True)
    for s in (192, 512): shot(icon(size=600, radius=0), s).convert('RGB').save(out('icon-%d.png' % s), optimize=True)   # letter within the middle 80%: safe under any mask shape
    br.close()
for n in ('favicon.svg', 'favicon.ico', 'favicon.png', 'favicon.webp', 'apple-touch-icon.png', 'icon-192.png', 'icon-512.png'):
    print('%-22s %6d bytes' % (n, os.path.getsize(out(n))))
