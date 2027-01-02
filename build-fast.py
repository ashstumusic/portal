import time
#!/usr/bin/env python3
"""Build the deployed index.html + cached assets from index-src.html.

Edit index-src.html + styles.css, then run: python3 build-fast.py && python3 scripts/prerender.py"""
import base64, io, json, re, sys, os
from fontTools.subset import Subsetter, Options, load_font, save_font

ROOT = "/home/oem/Documents/Websites/Ash Music"
os.chdir(ROOT)

# ---------- fonts: subset -> woff2 -> external file ----------
SUBSET_DIR = "Fonts/subsetted"
os.makedirs(SUBSET_DIR, exist_ok=True)

UNICODES = "U+0020-007E,U+00B7,U+00E9,U+2013-2014,U+2018-201F,U+2026,U+2022,U+2605,U+2715"
FIGMENT_TEXT = "A figment of my own imagination. HI, HOW ARE YOU"   # (the second: the 1-in-100 tagline)

FONT_FILES = [
    "Fonts/Header.ttf", "Fonts/Header-Italic.ttf",
    "Fonts/j.d.ttf", "Fonts/Handmade.otf",
    "Fonts/xperimental/Boiled-Pasta.ttf", "Fonts/Body.ttf",
    "Fonts/outfit/Outfit-VF.ttf",              # body text (OFL)
    "Fonts/archivonarrow/ArchivoNarrow-VF.ttf",  # small labels (OFL)
    "Fonts/crimsonpro/CrimsonPro-Italic-VF.ttf",  # quote (OFL)
    "Fonts/youngserif/YoungSerif-Regular.ttf",   # release/video titles (OFL, see Fonts/youngserif/OFL.txt)
    "Fonts/fraunces/Fraunces-Regular-opsz.ttf",  # no longer used by the site's stylesheet (lyrics are in SF Compact Text); still read by scripts/build_lyrics_pages.py
    "Fonts/sf/SF-Pro.ttf",                     # UI: Apple's SF Pro, normal width, all weights (owner, 2026-12-05: "use these as the system fonts", with permission)
    "Fonts/sf/SF-Pro-Italic.ttf",              # its italic, for book titles in the quote credits
    "Fonts/sf/SF-Compact-Text.ttf",            # body text and lyrics: Apple's SF Compact Text, regular (same message)
    "Fonts/nationalpark/NationalPark-VF.ttf",  # category labels such as "ALBUM" (OFL, see Fonts/nationalpark/OFL.txt)
    "Fonts/battambang/Battambang-Bold.ttf",  # release titles (OFL, see Fonts/battambang/OFL.txt)
    "Fonts/cabinsketch/CabinSketch-Bold.ttf",  # section headers (OFL, see Fonts/cabinsketch/OFL.txt)
    "Fonts/vastshadow/VastShadow-Regular.ttf",        # the name under the quote (OFL, see Fonts/vastshadow/OFL.txt)
]
FONT_RELPATHS = {}

print("Subsetting fonts...")
for f in FONT_FILES:
    opts = Options()
    opts.flavor = "woff2"
    opts.desubroutinize = True
    opts.hinting = False
    opts.drop_tables += ["FFTM", "meta"]
    font = load_font(f, opts)
    # Bricolage ships a width axis (75-100%) the site never uses: every rule
    # sets it at normal width. Pinning it drops the unused condensed outlines
    # from the file (weight and optical size stay variable).
    if f.endswith("BricolageGrotesque-VF.ttf"):
        from fontTools.varLib import instancer
        font = instancer.instantiateVariableFont(font, {"wdth": 100})
    # The quote face is only ever set at regular weight: ship that one
    # weight instead of the whole 200-900 range.
    if f.endswith("CrimsonPro-Italic-VF.ttf"):
        from fontTools.varLib import instancer
        font = instancer.instantiateVariableFont(font, {"wght": 400})
    # Body text and lyrics are only ever set at regular weight too.
    if f.endswith("RedditSansCondensed-VF.ttf"):
        from fontTools.varLib import instancer
        font = instancer.instantiateVariableFont(font, {"wght": 400})
    exact = FIGMENT_TEXT if f == "Fonts/j.d.ttf" else None
    # Cabin Sketch draws only the section headers ("Music", "Videos"...). Its sketched outlines are heavy (95KB for the
    # usual character set), so it ships with exactly the letters those headers use, read from the page itself: a new
    # or renamed header is picked up on the next build. (A header written by script would fall back to the UI font.)
    if f.endswith("CabinSketch-Bold.ttf"):
        _src = open("index-src.html", encoding="utf-8").read()
        _heads = re.findall(r'<h[1-6][^>]*class="[^"]*\bsection-h\b[^"]*"[^>]*>(.*?)</h[1-6]>', _src, flags=re.S)
        exact = "".join(re.sub(r"<[^>]+>", "", h) for h in _heads) + " "
        exact += exact.upper() + exact.lower()   # (both cases, in case the headers are ever set in capitals)
        assert len(_heads) >= 3, "no section headers found for the Cabin Sketch subset"
    # Vast Shadow sets one thing: the name under the quote ("Woody Guthrie"). Same treatment, read from the page.
    if f.endswith("VastShadow-Regular.ttf"):
        exact = "Woody Guthrie "   # (the quote moved to the footer in the plain face: the subset just keeps the name's letters)
        exact += exact.upper() + exact.lower()   # (it is shown in capitals by the stylesheet: both cases, so a style change cannot strand letters)
    if exact is not None:
        codes = sorted(set(ord(c) for c in exact))
    else:
        codes = []
        for r in UNICODES.replace("U+", "").split(","):
            if "-" in r:
                a, b = r.split("-")
                codes.extend(range(int(a, 16), int(b, 16) + 1))
            else:
                codes.append(int(r, 16))
    ss = Subsetter(options=opts)
    ss.populate(unicodes=codes)
    ss.subset(font)
    buf = io.BytesIO()
    save_font(font, buf, opts)
    woff2_data = buf.getvalue()
    stem = os.path.splitext(os.path.basename(f))[0]
    out_name = stem + ".woff2"
    out_path = os.path.join(SUBSET_DIR, out_name)
    with open(out_path, "wb") as fh:
        fh.write(woff2_data)
    print(f"  font {f}: {os.path.getsize(f)//1024}KB -> {len(woff2_data)//1024}KB woff2 -> {out_path}")
    FONT_RELPATHS[f] = f"{SUBSET_DIR}/{out_name}"

# ---------- CSS ----------
css = open("styles.css").read()
# Shared interaction/material layer used by every page (theme, palette,
# springs, glass header...). Appended so page rules can still override it.
css += "\n" + open("shared/kinetic.css").read()
css += "\n" + open("shared/psyche.css").read()   # homepage-only psychedelic layer
css += "\n" + open("shared/system.css").read()   # design system: type, spacing, radii, states (last word)
# the phone toolbar on tablets, touch screens and narrow windows (copies of the phone toolbar rules; see the script)
sys.path.insert(0, "scripts"); from compact_toolbar import compact_toolbar
css = compact_toolbar(css)
# The stylesheets raise a rule's priority with a run of ":not(#\\#)" (each one counts as an ID) - up to 60 in a row,
# about 330KB of the 790KB stylesheet. A run of N is written here as ONE ":not(#\\##\\#...)" with N IDs in it: the
# same priority, the same meaning (it matches every element), a third of the size, and much less for a phone to parse.
import re as _reNot
css = _reNot.sub(r"(?::not\(#\\#\)){2,}", lambda m: ":not(" + "#\\#" * (len(m.group(0)) // 9) + ")", css)
# Those runs only need to keep their ORDER: run lengths are renumbered smaller, keeping every gap of up to 3 exactly
# (a selector adds at most 2 real IDs of its own, so a gap of 3 or more already decides the winner whatever it is) -
# which rule wins is unchanged, and the shipped stylesheet loses about a third of the runs' weight.
# The numbers are kept in scripts/booster_scale.json, so a run keeps its number when other rules are deleted: worked out
# afresh from the runs present, a deleted rule closed its gap and moved every run above it down, and near the 255-ID cap
# a live rule then stopped tying with the capped ones and won (deleting dead rules moved the Press Kit's line 16px,
# 2026-12-20). A new run takes its place between its neighbours; where there is no room the build stops and says so.
_runs = [len(m) // 3 for m in _reNot.findall(r"(?<=:not\()(?:#\\#)+(?=\))", css)]
_scale_file = os.path.join("scripts", "booster_scale.json")
_map = {int(_k): _v for _k, _v in json.load(open(_scale_file)).items()}
for _v in sorted(set(_runs) - set(_map)):
    _lo = max(_k for _k in _map if _k < _v); _hi = min((_k for _k in _map if _k > _v), default=None)
    _m = _map[_lo] + min(_v - _lo, 3)
    assert _hi is None or (_m < _map[_hi] and (_hi - _v > 3 or _map[_hi] - _m == _hi - _v)), \
        "a booster run of %d has no place in %s between %d and %d: renumber the scale" % (_v, _scale_file, _lo, _hi)
    _map[_v] = _m
css = _reNot.sub(r":not\(((?:#\\#)+)\)", lambda m: ":not(" + "#\\#" * _map[len(m.group(1)) // 3] + ")", css)
# Hover styles only while a mouse/trackpad is in use. A touch screen keeps
# :hover on the last thing tapped, so a tapped toggle (shuffle, repeat...)
# kept its hover look and seemed stuck "on" until you tapped elsewhere.
# The page sets .touch on <html> on a finger press and clears it when a
# mouse moves; every :hover (including :not(:hover)) is tied to that here.
# :where() adds no specificity, so the cascade is unchanged.
import re as _re0
css = _re0.sub(r"(?<!hover):hover(?![\w-])", ":hover:where(:root:not(.touch) *)", css)
# Images the stylesheet references get a content-hash query, so a browser
# holding an older copy under the same name fetches the new one (a stale
# star sheet showed the old textures as squares).
import hashlib as _hl, re as _re
_CSS_IMG_V = {}   # path -> version tag, reused for the same image in the HTML
def _bust(m):
    path = m.group(2)
    if path.startswith(("data:", "http")) or "?" in path or not __import__("os").path.isfile(path): return m.group(0)
    _CSS_IMG_V[path] = _hl.sha256(open(path, 'rb').read()).hexdigest()[:8]
    return f"url({m.group(1)}{path}?v={_CSS_IMG_V[path]}{m.group(1)})"
css = _re.sub(r"""url\((['"]?)(Images/[^'")]+)\1\)""", _bust, css)
for _p in ("Images/embedded/hero-ash-stu-guitar-1280.webp", "Images/embedded/hero-ash-stu-guitar.webp", "Images/embedded/hero-ash-stu-guitar-2000.webp"):   # (the home photo's sizes, stamped
    _CSS_IMG_V[_p] = _hl.sha256(open(_p, 'rb').read()).hexdigest()[:8]                                     #  too: it was replaced, 2026-11-24)
for src_path, rel_path in FONT_RELPATHS.items():
    css = css.replace(f"url('{src_path}') format('truetype')", f"url('{rel_path}') format('woff2')")
    css = css.replace(f"url('{src_path}') format('opentype')", f"url('{rel_path}') format('woff2')")

def minify_css(s):
    # protect data URIs
    stash = []
    def keep(m):
        stash.append(m.group(0)); return f"\x00{len(stash)-1}\x00"
    s = re.sub(r"url\(data:[^)]+\)", keep, s)
    s = re.sub(r"/\*.*?\*/", "", s, flags=re.S)
    s = re.sub(r"\s+", " ", s)
    s = re.sub(r"\s*([{};,>~])\s*", r"\1", s)
    # Colons: only drop spaces AFTER them. A space BEFORE a colon can be a
    # descendant combinator (".a :is(.b)", ":root[x] :where(...)"); removing
    # it silently turned those into different, never-matching selectors.
    s = re.sub(r":\s+", ":", s)
    s = s.replace(";}", "}")
    s = re.sub(r"\x00(\d+)\x00", lambda m: stash[int(m.group(1))], s)
    return s.strip()

css_min = minify_css(css)
# (The override boosters - :not(#\#...), a run of id selectors naming an id no element has - written shorter: "#_" names
# an id nobody has either and counts the same, one id each, in two characters instead of three. A third off the boosters,
# which are most of the file: less for a phone to download and parse before the page can answer a tap. Only the output
# changes; the sources keep their boosters as written. No page may ever use id="_".)
css_min = css_min.replace('#\\#', '#_')
if os.environ.get('CSS_DUMP'): open(os.environ['CSS_DUMP'], 'w').write(css_min)   # (the stylesheet before layering, for checking tools)

# Cascade layers in place of those boosters (owner, 2026-12-01: "load as fast as physically possible"). The boosters were
# 1.3 MB of the 2.0 MB stylesheet; scripts/css_layers.py writes the same order of precedence with @layer - a rule goes in
# the layer of the number of IDs its selector counts - and drops them: the same rule wins everywhere, in a third of the
# text for the browser to read. The page's own <style> blocks go in the same layers (further down, _layer_inline).
from css_layers import layerize as _layerize, layerize_inline as _layerize_inline, inline_levels as _inline_levels
_PAGE_STYLES = re.findall(r"<style(?![^>]*\bid=)[^>]*>(.*?)</style>", open("index-src.html").read(), flags=re.S)
css_min = _layerize(css_min, extra_levels=[t for b in _PAGE_STYLES for t in _inline_levels(minify_css(b).replace('#\\#', '#_'))])
# Selectors that end in a list - ":is(.a, .b)" - are written once per ending, so the browser files each under a class
# instead of trying it on every element (scripts/css_buckets.py: half the time spent working out styles, measured).
from css_buckets import bucketize as _bucketize
css_min = _bucketize(css_min)
print("  selectors ending in a list: %d rewritten as %d" % _bucketize.last)
# The mouse-only guard is said BEFORE :hover, not after it (2027-01-02, "make the site 100x smoother and faster"). A browser tests
# the parts of one compound in the order written, and the moment it tests :hover on an element that is not the rule's own target
# it notes "what is inside this element depends on its hover". Every tap on a phone sets hover on the tapped element and all its
# parents; each noted one then had everything inside it restyled - a whole album card, twice (the one left and the one entered),
# 665 elements, 85ms on a slow phone, before the tap's own work began. With the guard first, a touch screen fails the guard and
# never reaches :hover, so nothing is noted and a tap restyles nothing for hover. Same selector, same weight, same length: with a
# mouse every rule matches exactly as before. Last, so the steps above (which look for the old order) are untouched.
def _guard_first(t): return t.replace(':hover:where(:root:not(.touch) *)', ':where(:root:not(.touch) *):hover')
css_min = _guard_first(css_min)

# Write external CSS file (audit tools penalize "zero stylesheets" and
# inline CSS bloats the HTML payload). The browser caches the file across
# repeat visits, and the single network request is offset by the smaller
# HTML parse time.
css_hash = __import__('hashlib').sha256(css_min.encode()).hexdigest()[:8]
css_out = f"styles.{css_hash}.min.css"
with open(css_out, "w") as fh:
    fh.write(css_min)
print(f"Wrote {css_out}: {len(css_min)//1024}KB")

# ---------- HTML ----------
html = open("index-src.html").read()

# ---------- SHOWS (dormant: drawn only while shows.json lists a date still to come; the format is in CONTENT.md) ----------
# With no such date the page carries nothing of it - no section, no toolbar button, no listing - and is exactly as before.
def _shows(html):
    import datetime as _dt, html as _h
    try: rows = json.load(open("shows.json", encoding="utf-8"))
    except FileNotFoundError: rows = []
    except ValueError as e: sys.exit(f"shows.json: not valid JSON ({e.__class__.__name__}: {e})")
    if not isinstance(rows, list): sys.exit("shows.json: must be a list of shows ([] for none)")
    today, keep = _dt.date.today(), []
    for n, r in enumerate(rows, 1):   # (a mistyped show stops the build: never a broken row on the live page)
        if not isinstance(r, dict): sys.exit(f"shows.json show {n}: not an object")
        bad = set(r) - {"date", "city", "venue", "time", "tickets", "note"}
        if bad: sys.exit(f"shows.json show {n}: unknown field(s) {sorted(bad)}")
        try: d = _dt.date.fromisoformat(str(r.get("date", "")))
        except ValueError: sys.exit(f"shows.json show {n}: date must be YYYY-MM-DD, got {r.get('date')!r}")
        for k in ("city", "venue"):
            if not str(r.get(k, "")).strip(): sys.exit(f"shows.json show {n}: {k} is missing")
        if r.get("tickets") and not str(r["tickets"]).startswith("https://"): sys.exit(f"shows.json show {n}: tickets must be an https:// link")
        if d >= today: keep.append((d, r))
    keep.sort(key=lambda x: x[0])
    if not keep:
        print("Shows: none to come (dormant)")
        return re.sub(r"<!--SHOWS-(NAV|LINK|SECTION)-->", "", html)
    e = lambda v: _h.escape(str(v), quote=True)
    TIX = '<svg aria-hidden="true" focusable="false" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 8a2 2 0 0 0 2-2h14a2 2 0 0 0 2 2v2a2 2 0 0 0 0 4v2a2 2 0 0 0-2 2H5a2 2 0 0 0-2-2v-2a2 2 0 0 0 0-4z"/><path d="M14 6v12" stroke-dasharray="2 2.5"/></svg>'
    ICO = lambda c, w: f'<svg class="{c}" aria-hidden="true" focusable="false"{w} viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 8a2 2 0 0 0 2-2h14a2 2 0 0 0 2 2v2a2 2 0 0 0 0 4v2a2 2 0 0 0-2 2H5a2 2 0 0 0-2-2v-2a2 2 0 0 0 0-4z"/></svg>'
    li = []
    for d, r in keep:
        when = f"{d:%B} {d.day}, {d.year}"
        where = e(r["venue"]) + (f' · {e(r["time"])}' if r.get("time") else "") + (f' · {e(r["note"])}' if r.get("note") else "")
        btn = (f'<a class="rel-btn show-tix" href="{e(r["tickets"])}" target="_blank" rel="noopener noreferrer" aria-label="Tickets: {e(r["city"])}, {when}">{TIX}<span class="btn-word" aria-hidden="true">Tickets</span></a>' if r.get("tickets") else "")
        li.append(f'<li class="show-row" data-date="{d}"><time class="show-date" datetime="{d}"><span class="show-mon">{d:%b}</span><span class="show-day">{d.day}</span><span class="sr-only"> {d.year}</span></time>'
                  f'<span class="show-where"><span class="show-city">{e(r["city"])}</span><span class="show-venue">{where}</span></span>{btn}</li>')
    ld = [{"@context": "https://schema.org", "@type": "MusicEvent", "name": "ash stu at " + r["venue"], "startDate": str(d), "eventStatus": "https://schema.org/EventScheduled",
           "location": {"@type": "Place", "name": r["venue"], "address": r["city"]}, "performer": {"@type": "MusicGroup", "name": "ash stu", "url": "https://ashstu.art/"},
           **({"offers": {"@type": "Offer", "url": r["tickets"]}} if r.get("tickets") else {})} for d, r in keep]
    sec = ('<section class="section shows-section sec-fold" id="shows" aria-labelledby="shows-h">\n'
           f'  <h2 class="section-h" id="shows-h">{ICO("section-ico", "")}Shows</h2>\n'
           '  <div class="rel-btns sec-btns"><button type="button" class="rel-btn rel-dl sec-toggle" aria-expanded="false" aria-controls="shows-body" aria-label="Expand Shows"><svg class="rel-dl-ico sec-chev" aria-hidden="true" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><polyline points="6 9 12 15 18 9"/></svg><span class="btn-word" aria-hidden="true">Expand</span></button></div>\n'
           '  <div class="section-inner" id="shows-body"><ul class="shows-list" role="list">' + "".join(li) + '</ul></div>\n'
           # (a date that passes between builds leaves the page that day; with none left, the section and its buttons go too)
           "  <script>(function(){var t=new Date(),p=function(n){return(n<10?'0':'')+n},d=t.getFullYear()+'-'+p(t.getMonth()+1)+'-'+p(t.getDate()),s=document.getElementById('shows');[].forEach.call(s.querySelectorAll('.show-row'),function(l){if(l.getAttribute('data-date')<d)l.remove()});if(!s.querySelector('.show-row')){s.remove();[].forEach.call(document.querySelectorAll('a[href=\"#shows\"]'),function(a){(a.parentNode.tagName=='LI'?a.parentNode:a).remove()})}})()</script>\n"
           '  <script type="application/ld+json">' + json.dumps(ld, ensure_ascii=False).replace("</", "<\\/") + '</script>\n'
           '</section>\n')
    nav = f'    <li><a href="#shows">{ICO("nav-ico", " width=\"16\" height=\"16\"").replace("stroke-width=\"2.2\"", "stroke-width=\"2\"")}<span>Shows</span></a></li>'
    print(f"Shows: {len(keep)} to come")
    return html.replace("<!--SHOWS-NAV-->", nav).replace("<!--SHOWS-LINK-->", '  <a href="#shows">Shows</a>').replace("<!--SHOWS-SECTION-->", sec)
html = _shows(html)
# (the page's own <style> blocks in the stylesheet's layers: an unlayered rule would outrank every layered one)
html = re.sub(r"(<style(?![^>]*\bid=)[^>]*>)(.*?)(</style>)", lambda m: m.group(1) + _guard_first(_bucketize(_layerize_inline(minify_css(m.group(2)).replace('#\\#', '#_')))) + m.group(3), html, flags=re.S)

# drop stylesheet link, inject external stylesheet + font preloads
html = re.sub(r'<link rel="stylesheet"[^>]*>', "", html)
html = re.sub(r'<link rel="preload"[^>]*>\n?', "", html)
# Only preload the fonts used above the fold (hero name: Logo, fallback:
# Display). The rest (italic, handwriting, grit, body) are used below the
# fold and load lazily on first use via font-display: swap - preloading
# them all just burns ~90KB of rural-cell-tower bandwidth on a race the
# first paint never waits on.
# (UI = Bricolage is the nav and all body text; Outfit used to be preloaded
# here but nothing on the page renders in it any more, so that preload was
# 20KB fetched at top priority and thrown away.)
_PRELOAD_FONTS = {"Fonts/xperimental/Boiled-Pasta.ttf", "Fonts/sf/SF-Pro.ttf",
                  # (also the small ones whose late arrival moved the page: the quote's name above Videos gained a line when
                  # Vast Shadow arrived, the About tagline changed size when its handwriting did, and the category labels;
                  # a page opened at a section - /videos/, /about/ - jumped as they landed)
                  "Fonts/vastshadow/VastShadow-Regular.ttf", "Fonts/j.d.ttf", "Fonts/nationalpark/NationalPark-VF.ttf"}
preloads = "\n".join(
    f'<link rel="preload" href="{rel}" as="font" type="font/woff2" crossorigin>'
    for src, rel in FONT_RELPATHS.items() if src in _PRELOAD_FONTS
) + '\n<link rel="preload" as="image" href="Images/embedded/hero-ash-stu-guitar.webp" imagesrcset="Images/embedded/hero-ash-stu-guitar-1280.webp 1280w, Images/embedded/hero-ash-stu-guitar.webp 1400w, Images/embedded/hero-ash-stu-guitar-2000.webp 2000w" imagesizes="(min-aspect-ratio: 11/10) and (min-width: 560px) 80vw, 100vw" fetchpriority="high">'
# (the chalk stars' sheet, fetched from the start - at low priority, behind the first screen's own files - so the stars
# are there the moment they are placed: owner, 2026-12-02, "i want the stars to pop up just as instantly as the falling confetti")
# (2026-12-11, performance: fetched as soon as the home photo is in, not alongside it - on a slow phone the two shared the line and the
# photo, the largest thing on the first screen, took 3.3s; the stars are placed later still, when psyche.js runs, so they are no later)
preloads += ('\n<script>(function(){var d=0;function go(){if(d)return;d=1;var l=document.createElement("link");l.rel="preload";l.as="image";'
             'l.href="Images/chalk-stars.webp?v=4";l.crossOrigin="anonymous";document.head.appendChild(l);}'   # (crossorigin: a mask is fetched that way, and a preload fetched otherwise is not reused)
             # (2026-12-16, mobile first: fetched once the main script is in - window.__late, run by the loader below, which runs the
             # About pencil texture's fetch there too - not when
             # the photo is: on a slow phone the sheet (190 KB) shared the line with the main script, and the buttons came to life
             # ~1.2s later. On a phone the first screen is the home section, where no star is ever placed.)
             '(window.__late=window.__late||[]).push(go);setTimeout(go,6000);})();</script>')
# (2026-12-18, "sub 1 second": the home photo's preload goes first in the page, just after the viewport line - at the end of the head
# it was found only once ~15 KB of the page had come, and on a slow phone the photo is what the first screen waits for)
_hero_pl = re.search(r'\n<link rel="preload" as="image" href="Images/embedded/hero-ash-stu-guitar[^>]*>', preloads).group(0)
preloads = preloads.replace(_hero_pl, '')
_cs = re.search(r'<meta name="viewport"[^>]*>', html)   # (after the viewport line, not before it: before it a phone takes the page as 980px wide and fetched the 2000px photo as well)
html = html[:_cs.end()] + _hero_pl + html[_cs.end():]
html = html.replace("</head>", f'{preloads}\n<link rel="stylesheet" href="{css_out}"/>\n</head>')
# the privacy promise's link carries a tag from its text, so a browser holding an older copy fetches the new one when the text
# changes (GitHub Pages lets browsers keep a page for 10 minutes)
_pv = open(os.path.join("scripts", "build_lyrics_pages.py"), encoding="utf-8").read()
_pv = _pv[_pv.find("priv_body = '''"):_pv.find("</main>'''")]
html = html.replace('href="/privacy/"', 'href="/privacy/?v=' + __import__('hashlib').sha256(_pv.encode()).hexdigest()[:8] + '"')

# icons: cache-bust them when the artwork changes (favicon.ico for old browsers and the bare /favicon.ico request,
# favicon.svg for browsers that take vector icons, a square opaque PNG for iOS, and the manifest for Android)
_fv = __import__('hashlib').sha256(open("favicon.svg", "rb").read()).hexdigest()[:8]
for _n in ('favicon.ico', 'apple-touch-icon.png', 'site.webmanifest'):
    assert f'href="{_n}"' in html, _n
    html = html.replace(f'href="{_n}"', f'href="{_n}?v={_fv}"')
html = html.replace('<link href="favicon.svg"', f'<link href="favicon.svg?v={_fv}"')   # the vector icon (browsers that take SVG icons prefer it)
# (the pages made apart from this one - the 404 page, the privacy page - get the same version, or a browser that kept the old icon shows it there)
for _pg in ('404.html', os.path.join('privacy', 'index.html')):
    _t = open(_pg, encoding='utf-8').read()
    _u = re.sub(r'href="/(favicon\.(?:svg|ico)|apple-touch-icon\.png)(?:\?v=[0-9a-f]+)?"', lambda m: f'href="/{m.group(1)}?v={_fv}"', _t)
    if _u != _t: open(_pg, 'w', encoding='utf-8').write(_u)

# minify JSON-LD
def min_jsonld(m):
    return '<script type="application/ld+json">' + json.dumps(json.loads(m.group(1)), separators=(",", ":")) + "</script>"
html = re.sub(r'<script type="application/ld\+json">(.*?)</script>', min_jsonld, html, flags=re.S)

# Images stay ordinary files: lazy-loaded where they sit below the fold,
# cached by the browser, and shared with every song page (each of those is a
# copy of this page). Nothing is inlined as base64 any more.
#
# An image the stylesheet also draws (the hero photo is both an <img> and a
# CSS background) must use the very same URL in the HTML, version tag and
# all: with two different URLs the browser downloaded the hero twice.
def _same_url_as_css(m):
    v = _CSS_IMG_V.get(m.group(2))
    return f'{m.group(1)}="{m.group(2)}?v={v}"' if v else m.group(0)
_script_re = re.compile(r'(<script\b[^>]*>.*?</script>)', re.S)
_parts = _script_re.split(html)
for _i in range(0, len(_parts), 2):  # even indices = markup outside <script>
    _parts[_i] = re.sub(r'(src|href)="(Images/[^"?]+)"', _same_url_as_css, _parts[_i])
    # (and inside srcset / imagesrcset lists: the browser picks from those, so an untagged entry there was a second download)
    _parts[_i] = re.sub(r'((?:image)?srcset)="([^"]+)"', lambda m: m.group(1) + '="' + re.sub(r'(Images/[^\s,?]+)', lambda q: q.group(1) + ('?v=' + _CSS_IMG_V[q.group(1)] if q.group(1) in _CSS_IMG_V else ''), m.group(2)) + '"', _parts[_i])
html = "".join(_parts)
# The head script that waits for the pencil-shading image before showing the name's shading asks for it by the
# stylesheet's exact URL too (it asked for the bare "/Images/pencil-hatch.webp", so the 216KB image was downloaded twice).
if _CSS_IMG_V.get("Images/pencil-hatch.webp"):
    html = html.replace('h.src="/Images/pencil-hatch.webp"', 'h.src="/Images/pencil-hatch.webp?v=' + _CSS_IMG_V["Images/pencil-hatch.webp"] + '"')

# Externalize the main script: one hashed, cached file instead of an
# inline render-blocking block that re-downloads every visit. `defer` runs
# it after the prerendered DOM is ready; the inline data-all JSON (injected
# later by prerender.py) and any content JSON lives in the page already.
def minify_js_body(body):
    # light JS minify: strip full-line comments + blank lines; trailing
    # line comments are risky, so leave them in place
    lines = []
    for ln in body.split("\n"):
        t = ln.strip()
        if not t or t.startswith("//"):
            continue
        lines.append(t)
    return "\n".join(lines)

# The main script is the LARGEST plain inline <script> (not the first one: the first is a few
# lines that must run before the first paint, and taking it by mistake left ~125KB of script
# inside the page, where it delayed the first paint and was downloaded again on every visit).
# The small inline scripts that follow it rely on what it sets up, so they go into the same
# file, in the same order, each in its own try block so one failing cannot stop the rest.
_plain = list(re.finditer(r"<script>(.*?)</script>", html, flags=re.S))
if _plain:
    _m = max(_plain, key=lambda m: len(m.group(1)))
    _tail = [m for m in _plain if m.start() > _m.start()]
    _end = _m.end()
    for m in _tail:
        assert not html[_end:m.start()].strip(), "markup between the main script and a later inline script"
        _end = m.end()
    # (Each of those later scripts is run as its own short task, in the same order (owner, 2026-12-01: "Total Blocking
    # Time of 0ms"): run back to back they were one task of about a second on a phone, during which a tap got no answer.
    # After each one, if 8ms have gone by, the browser gets a turn (a message to itself: no timer delay) before the next.
    # window.__mainReady resolves when the last has run; the loader waits for it before the scripts that build on them.
    # None of them declares a global by "var" or "function" - they set window.x where they share - so running each inside
    # a function changes nothing they can see.)
    js_src = _m.group(1) + "\n;window.__mainReady=new Promise(function(done){var q=[" + ",".join(
        "function(){\n" + m.group(1) + "\n}" for m in _tail) + (
        "],i=0,ch=new MessageChannel();"
        "function run(){var t=performance.now();while(i<q.length){try{q[i++]()}catch(e){(function(e){setTimeout(function(){throw e})})(e)}"
        "var w=window.__jobWait;if(w){window.__jobWait=null;w.then(run,run);return}"   # (a job that goes on in short turns of its own - the first tidy-up, markFirst in index-src - is waited for before the next)
        ""
        "if(i<q.length&&performance.now()-t>8){ch.port2.postMessage(0);return}}done()}"
        "ch.port1.onmessage=run;ch.port2.postMessage(0)});")
    _esb0 = os.path.join(ROOT, "node_modules", ".bin", "esbuild")
    # LAZY KIT (audit, 2026-12-18): the documents, downloads and ZIP makers - about a third of this script - are only
    # used when a visitor opens or saves a file. They are marked /*@lazy-kit*/ ... /*@end-lazy-kit*/ in index-src and
    # go in a file of their own, fetched once the page is idle (or on first use, if that comes sooner). In their place,
    # each name the rest of the page calls is a stand-in that loads the file and then calls the real one, which the
    # loaded file puts in its place (a global function declaration replaces the stand-in).
    _LAZY_NAMES = ['kitDoc', 'kitPhoto', 'kitPhotoShow', 'kitSaveOne', 'kitZip', 'songDownload', 'videoDownload', 'albumZip']
    _lz = re.findall(r"/\*@lazy-kit\*/(.*?)/\*@end-lazy-kit\*/", js_src, flags=re.S)
    if _lz:
        import subprocess as _sp0
        _kit_src = "\n".join(_lz)
        for _n in _LAZY_NAMES: assert re.search(r"^function " + _n + r"\(", _kit_src, re.M), _n
        _kit_min = _sp0.run([_esb0, "--minify-whitespace", "--minify-syntax", "--target=es2020", "--legal-comments=none"],
                            input=_kit_src, capture_output=True, text=True, check=True).stdout
        _kit_out = "kit.%s.js" % __import__('hashlib').sha256(_kit_min.encode()).hexdigest()[:8]
        for _old in __import__('glob').glob("kit.*.js"):
            if _old != _kit_out: os.remove(_old)
        open(_kit_out, "w").write(_kit_min)
        js_src = re.sub(r"/\*@lazy-kit\*/.*?/\*@end-lazy-kit\*/", "", js_src, flags=re.S)
    # EARLY FIT (2026-12-18, "polish"): the home panel's fitting - its cover, words and Expand sized to the room - is marked /*@early-fit*/ ...
    # /*@end-early-fit*/ in index-src and also built into a small file of its own, which the loader runs as soon as the home photo is in. The
    # panel waits unseen for its first fitting (so it never appears at a stand-in size and then grows); on a slow phone that waited for the
    # main script, ~3s, and half the first screen stood empty for two seconds after the photo. The main script keeps its copy for every
    # later fitting (resizes, fonts) and comes to the same sizes.
    global _fit_out
    _fit_out = None
    _ef = re.findall(r"/\*@early-fit\*/(.*?)/\*@end-early-fit\*/", js_src, flags=re.S)
    if _ef:
        import subprocess as _sp1
        _fonts = "\n".join(re.search(r"^var %s=[^\n]*;" % n, js_src, re.M).group(0) for n in ("UIF", "APF"))
        # (the titles' lettering first - it changes the featured title's box, which the fitting measures - then the fitting; then the column is
        # shown: its colours and buttons are already as they will be, so it no longer waits for the main script's tidy-up, .tidy)
        _fit_src = ("(function(){" + _fonts + "\n" + "\n".join(_ef) + "\ntry{toonTitles()}catch(e){}try{heroFitSettle()}catch(e){}"
                    "var p=document.getElementById('party');if(p&&p.classList.contains('fit-done'))p.classList.add('tidy');})();")
        assert "function heroFitSettle(" in _fit_src
        _fit_min = _sp1.run([_esb0, "--minify", "--target=es2020", "--legal-comments=none"], input=_fit_src, capture_output=True, text=True, check=True).stdout
        _fit_out = "fit.%s.js" % __import__('hashlib').sha256(_fit_min.encode()).hexdigest()[:8]
        for _old in __import__('glob').glob("fit.*.js"):
            if _old != _fit_out: os.remove(_old)
        open(_fit_out, "w").write(_fit_min)
        print(f"Wrote {_fit_out}: {len(_fit_min)//1024}KB")
        js_src = ("var _kpdlg=null,__kitP=null;function __kitLoad(){return __kitP||(__kitP=new Promise(function(ok,no){"
                  "var s=document.createElement('script');s.src='/" + _kit_out + "';s.onload=ok;"
                  "s.onerror=function(){__kitP=null;s.remove();no(new Error('kit'))};document.head.appendChild(s)}))}"
                  + "".join("function %s(){var a=arguments,t=this;return __kitLoad().then(function(){return window.%s.apply(t,a)})}" % (n, n) for n in _LAZY_NAMES)
                  + "(function(){function f(){window.whenIdle(function(){__kitLoad().catch(function(){})},4000)}if(document.readyState==='complete')f();else addEventListener('load',f)})();\n"   # (the loader may start this script after the page's load event)
                  + js_src)
        print(f"Wrote {_kit_out}: {len(_kit_min)//1024}KB (documents and downloads, loaded when idle)")
    if os.path.exists(_esb0):
        import subprocess as _sp0
        js_min = _sp0.run([_esb0, "--minify", "--target=es2020", "--legal-comments=none"], input=js_src,
                          capture_output=True, text=True, check=True).stdout
    else:
        js_min = minify_js_body(js_src)
    js_hash = __import__('hashlib').sha256(js_min.encode()).hexdigest()[:8]
    js_out = f"main.{js_hash}.js"
    for _old in __import__('glob').glob("main.*.js"):
        if _old != js_out: os.remove(_old)
    with open(js_out, "w") as fh:
        fh.write(js_min)
    html = html[:_m.start()] + f'<script src="{js_out}" defer></script>' + html[_end:]
    print(f"Wrote {js_out}: {len(js_min)//1024}KB")

# Shared interaction script (shared/kinetic.js), minified by esbuild into a
# hashed file next to main.*.js, loaded deferred at the end of <body>.
import subprocess as _sp
_esb = os.path.join(ROOT, "node_modules", ".bin", "esbuild")
if os.path.exists(_esb):
    _k = _sp.run([_esb, "--minify", "--target=es2020", "--legal-comments=none"], input=open("shared/kinetic.js").read(),
                 capture_output=True, text=True, check=True).stdout
else:
    print("  (esbuild not found: shipping shared/kinetic.js unminified; run npm install)")
    _k = open("shared/kinetic.js").read()
k_out = f"kinetic.{__import__('hashlib').sha256(_k.encode()).hexdigest()[:8]}.js"
open(k_out, "w").write(_k)
html = html.replace("</body>", f'<script src="{k_out}" defer></script>\n</body>', 1)
print(f"Wrote {k_out}: {len(_k)//1024}KB")

# Homepage-only psychedelic layer (shared/psyche.js), same treatment.
if os.path.exists(_esb):
    _p = _sp.run([_esb, "--minify", "--target=es2020", "--legal-comments=none"], input=open("shared/psyche.js").read(),
                 capture_output=True, text=True, check=True).stdout
else:
    _p = open("shared/psyche.js").read()
p_out = f"psyche.{__import__('hashlib').sha256(_p.encode()).hexdigest()[:8]}.js"
open(p_out, "w").write(_p)
html = html.replace("</body>", f'<script src="{p_out}" defer></script>\n</body>', 1)

# The three scripts start AFTER the first paint. With plain `defer` the browser ran all of them
# (about 130KB) before it painted anything, so a slow phone showed a blank page while it worked.
# They are still downloaded straight away (preload), then run in order (main, kinetic, psyche)
# one frame after the page is parsed; in a background tab, where frames do not happen, at once.
# (the stars' script before the menus' one: owner, 2026-12-02, "i want the stars to pop up just as instantly as the falling
# confetti" - neither needs the other to have started: each asks for the other only when it is used)
_late = [u for u in (globals().get("js_out"), p_out, k_out) if u]
for u in _late:
    assert f'<script src="{u}" defer></script>' in html, u
    html = html.replace(f'<script src="{u}" defer></script>\n', "").replace(f'<script src="{u}" defer></script>', "")
# (No preload for them: fetched in parallel they took bandwidth from the stylesheet the first paint waits for; they are
# fetched when the loader below adds them, right after the page is parsed.)
# (If the main script does not arrive - a dropped connection, a blocked file - or arrives but fails before the Show buttons
# are wired up (window.openSection), the page drops its "js" mark and shows every section open, as it does with scripts
# switched off: the folded sections would otherwise stay shut with nothing able to open them. Chaos QA, 2026-11-29.)
# (nojs: the main script failed, so every section and track list shows open - their fold buttons say so too, for screen readers: 2026-12-15 stress loop)
# (window.__allReady: every script the loader runs has run - the menus' and the stars' as well as the main one; a press held before the page was
# ready waits for it, 2026-12-19: the menu is opened by kinetic.js, which runs after the main script, and a press replayed at __mainReady fell on nothing)
_loader = ('<script>(function(s){var d=document,done=0,R;window.__allReady=new Promise(function(r){R=r});function nojs(){d.documentElement.classList.remove("js");d.querySelectorAll(".sec-toggle[aria-expanded],.rel-tl-toggle[aria-expanded]").forEach(function(b){b.setAttribute("aria-expanded","true")})}function late(){var q=window.__late||[];window.__late={push:function(f){f()}};for(var i=0;i<q.length;i++)try{q[i]()}catch(x){}}function go(){if(done)return;done=1;s.slice(1).forEach(function(u){var l=d.createElement("link");l.rel="preload";l.as="script";l.href=u;d.head.appendChild(l)});function rest(){var k=s.slice(1),n=k.length;if(!n)return R();k.forEach(function(u){var x=d.createElement("script");x.src=u;x.async=false;x.onload=x.onerror=function(){if(--n===0)setTimeout(R,0)};d.body.appendChild(x)})}var e=d.createElement("script");e.src=s[0];e.onerror=function(){late();nojs();rest()};e.onload=function(){late();(window.__mainReady||Promise.resolve()).then(function(){if(!window.openSection)nojs();rest()})};d.body.appendChild(e)}'
           # (the main script runs its parts as short tasks and says when the last is done - window.__mainReady; the other two
           # are fetched meanwhile (preload) and run after it, in order, as before)
           'function after(){if(d.hidden)return go();requestAnimationFrame(function(){setTimeout(go,0)});setTimeout(go,600)}'
           # (On the home page the full stylesheet loads without holding the first paint - scripts/critical_css.py; the scripts
           # wait for it (window.__css), so nothing measures a page that is only partly styled. Elsewhere there is no wait.)
           'function start(){d.readyState==="loading"?d.addEventListener("DOMContentLoaded",after):after()}'
           # (2026-12-16, mobile first: the scripts are fetched as soon as the home photo is in - before, only once the full
           # stylesheet had arrived, which on a slow phone was ~4.3s; they still run only after it)
           # (2026-12-18: the page's content, its own file now - window.__dataUrl, scripts/prerender.py - is fetched then too and put back as
           # the data-all block before the main script runs; if it does not come, the main script fetches the content files itself)
           'function dp(){var u=window.__dataUrl;if(u&&!window.__dataP)window.__dataP=fetch(u).then(function(r){if(!r.ok)throw 0;return r.text()}).then(function(t){var x=d.createElement("script");x.type="application/json";x.id="data-all";x.textContent=t;d.body.appendChild(x)}).catch(function(){});return window.__dataP||Promise.resolve()}'
           '(function(){function p(){dp();' + (('if(!window.__fitGo){window.__fitGo=1;var f=d.createElement("script");f.src="' + _fit_out + '";d.body.appendChild(f)}') if globals().get('_fit_out') else '') + 's.forEach(function(u){var l=d.createElement("link");l.rel="preload";l.as="script";l.href=u;d.head.appendChild(l)})}var i=d.querySelector(".hero-split-photo");if(i&&!i.complete){i.addEventListener("load",p);i.addEventListener("error",p)}else p()})();'
           '(window.__css||Promise.resolve()).then(dp,dp).then(start,start)})(' + __import__("json").dumps(_late) + ')</script>')
html = html.replace("</body>", _loader + "\n</body>", 1)
print(f"Wrote {p_out}: {len(_p)//1024}KB")

# ── PRESS KIT ─────────────────────────────────────────────────────────────────────────────────────────────────────
# No ZIP is kept anywhere (owner's request: "just compile it all live, dont pre zip it. that takes up too much storage
# on github"). The kit is a list of files already on the site, written here into the page (kit-data); pressing Download
# makes the ZIP in the visitor's browser from them (kitZip in index-src.html). What is in it:
#   Songs/        the kit's songs (KIT_SONGS), the site's own recordings, labelled "Ash Stu - Press Kit" with Headshot
#                 as their cover (the label is written in the browser; the sound is the site's file, unchanged)
#   the fact sheet and the lyrics (plain text, written here into Images/press-kit/)
#   Photos/       the PNGs in Images/press-kit/
KIT_DIR = os.path.join(ROOT, "Images", "press-kit")
KIT_TOP = "Ash Stu - Press Kit/"
KIT_SONGS = ["Drive Me Home", "Still Sad", "Summertime Even on the Moon"]   # (owner, 2026-12-17: "Swap dirge for ducklings with drive me home in the epk")   # (three: owner, 2026-12-02, "remove the fourth and fifth track from the epk" - Worship Song and You Are What You Love were those two)
# (the kit's photos: just the three a booker needs - the headshot, the live shot, the one with the guitar. Owner,
# 2026-12-02: "reduce the press kit photos to just the best and most essential 3". Only the photos named here are in
# the kit; the other PNGs stay in the folder, out of the kit, should one be wanted back.)
# (a fourth: owner, 2026-12-03, "add epk-ash-stu-piano.webp?v=2 to the press kit" - Live at the Piano, made by scripts/stage_photos.py)
# (the two alley photos and the two keyboard photos named alike, in sequence, each pair side by side: owner, 2026-12-03)
# (owner, 2026-12-03, later: "remove keyboard-2" - out of the kit; its PNG stays in the folder like the others not named here)
KIT_PHOTO_ORDER = ["Ash Stu - Headshot.png", "Ash Stu - Keyboard.png", "Ash Stu - Guitar.png"]   # (owner, 2026-12-05 night: "remove guitar-2 and rename guitar-1 to just Guitar")
KIT_VIDEOS = ["The Cloud for the Desert", "Theory of Hope"]   # (owner's choice: live solo acoustic performances, the first leads)
KIT_VIDEO_NOTE = ""   # (owner's request, 2026-11-23: "remove the live, and solo acoustic")
KIT_SONG_COVER = "Images/embedded/kit-song-cover-headshot.jpg"   # (the stairway headshot, the owner's original, 2026-12-26)   # (Headshot as a JPEG: the picture music apps show for the kit's songs)
# The artist's facts, as the site states them (About section, contact line). One place to change them: the Fact Sheet
# and the press kit card are both written from here.
KIT_FACTS = {
    "pitch": "Singer-songwriter from Guthrie, Oklahoma, formerly known as Ashton\u00a0Stubblefield.",   # (owner, 2026-12-15: "reduce the bio back to just" this)   # (no genre word: owner, 2026-12-05, of the reviews - "do the rest")   # (the longer one-liner, written with the owner: 2026-12-15)
    "from": "Guthrie, Oklahoma",
    "aka": "Ashton Stubblefield",
    "email": (re.search(r'mailto:([^"?]+)', open(os.path.join(ROOT, "index-src.html"), encoding="utf-8").read()) or [None, ""])[1],
    "site": "https://ashstu.art",
}
# Photo credits: shown on each of these photos on the page and listed in the Fact Sheet.
PHOTOGRAPHERS = {"Emma Evans": "https://www.linkedin.com/in/emma-evans-13835a245/"}   # (her LinkedIn: owner, 2026-11-28)
_KIT_CREDIT = {"Ash Stu - Keyboard.png": "Emma Evans"}   # (owner, 2026-12-27: no credit, date or copyright for the Headshot and Guitar)
# Each photo's wall label, as Mia Baker's painting has one (owner, 2026-12-26): photographer where credited, title, medium.
# No photographer named a photo, so each is Untitled.
_KIT_LABEL = ("Ash Stu - Headshot.png", "Ash Stu - Keyboard.png", "Ash Stu - Guitar.png")
def _kit_label(f): return ", ".join(([_KIT_CREDIT[f]] if f in _KIT_CREDIT else []) + ["Untitled"]) + ". Photograph."
_KIT_THUMB = {"Ash Stu - Headshot.png": "epk-ash-stu-headshot.webp?v=orig2", "Ash Stu - Headshot-2.png": "epk-ash-stu-singing.webp?v=5",
              "Ash Stu - Headshot-3.png": "epk-ash-stu-guitar-door.webp?v=2", "Ash Stu - Guitar.png": "epk-ash-stu-alley.webp?v=3",
              
              "Ash Stu - Keyboard.png": "epk-ash-stu-performing.webp?v=5",
              "Ash Stu - Keyboard-2.png": "epk-ash-stu-piano.webp?v=11"}
def _kit_view_copy(f):
    """The copy the photo viewer shows: the whole photo at its full size, as a WebP (about a tenth of the PNG).
    (owner, 2026-11-25: "the pixel dimensions of the two new photos do not pop up on mobile": the viewer showed the
    page's small copy until the full PNG arrived, and the two new ones are 2.7 and 4.5 MB, so on a phone the sharp
    picture took half a minute or never came.) Download still gives the PNG itself. Made again only when the PNG changes."""
    import hashlib
    src = os.path.join(KIT_DIR, f)
    tag = hashlib.sha1(open(src, "rb").read()).hexdigest()[:8]
    rel = "Images/embedded/view/" + re.sub(r"[^a-z0-9]+", "-", f.rsplit(".", 1)[0].lower()).strip("-") + ".webp"
    dst = os.path.join(ROOT, rel)
    if not os.path.exists(dst) or os.path.getmtime(dst) < os.path.getmtime(src):
        try:
            from PIL import Image
        except ImportError:
            return ""   # (no Pillow here: the viewer falls back to the PNG)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        Image.open(src).convert("RGB").save(dst, "WEBP", quality=90, method=6)
        print("Press kit: viewer copy " + rel)
    return rel + "?v=" + tag
def _press_kit():
    import json as _json
    rels = _json.load(open(os.path.join(ROOT, "releases.json"), encoding="utf-8"))
    lyr = _json.load(open(os.path.join(ROOT, "lyrics.json"), encoding="utf-8"))
    def find(title):
        for ri, r in enumerate(rels):
            for ti, t in enumerate(r.get("tracks") or []):
                if t["title"].lower() == title.lower(): return ri, ti, r, t
        return None
    def date_of(r):
        m = re.match(r"(\d{4})-(\d{2})-(\d{2})$", r.get("date") or "")
        if not m: return str(r.get("year") or "")
        return ["January","February","March","April","May","June","July","August","September","October","November","December"][int(m[2]) - 1] + f" {int(m[3])}, {m[1]}"
    def year_of(r): return (r.get("date") or "")[:4] or str(r.get("year") or "")
    def size(rel_path): return os.path.getsize(os.path.join(ROOT, rel_path))
    def length(rel_path):   # "2:23" (empty if it cannot be read)
        try:
            from mutagen.mp3 import MP3
            n = round(MP3(os.path.join(ROOT, rel_path)).info.length); return f"{n // 60}:{n % 60:02d}"
        except Exception: return ""
    def fmt(n): return f"{n / 1048576:.1f} MB" if n >= 104858 else f"{max(1, round(n / 1024))} KB"
    files = []
    songs = [x for x in (find(t) for t in KIT_SONGS) if x]
    for k, (ri, ti, r, t) in enumerate(songs, 1):
        files.append({"path": KIT_TOP + "Songs/" + t["title"] + " - " + r["name"] + ".mp3", "src": t["file"], "type": "song", "title": t["title"],   # ("its name - the album it's from", as listed on the page)
                      "ri": ri, "ti": ti, "from": r["name"] + (" (" + year_of(r) + ")" if year_of(r) else ""), "length": length(t["file"]), "tag": dict(next((z.get("tag") for z in ((r.get("zip") or {}).get("files") or []) if z.get("src") == t["file"] and z.get("tag")), None) or {"title": t["title"], "album": "Ash Stu - Press Kit", "track": f"{k}/{len(songs)}", "cover": KIT_SONG_COVER})})   # (owner, 2026-12-04: each kit song carries its own album's details and cover, as its album download does; the kit label only if the album gives none)
    photos = [f for f in KIT_PHOTO_ORDER if os.path.exists(os.path.join(KIT_DIR, f))]   # (the photos named above, in that order)
    # the two text files
    # the live videos' songs too (owner's request): their words as on the release they are from (lyrics.json, keyed by the
    # release's song file, or by its lyrics file for a song not released yet), never the video's captions
    vsongs = []
    for title in KIT_VIDEOS:
        for r in rels:
            hit = next((t for t in (r.get("tracks") or []) if t["title"].lower() == title.lower()), None)
            key = hit and hit["file"]
            if not hit:
                up = next((t for t in (r.get("upcoming") or []) if t["title"].lower() == title.lower()), None)
                key = up and up.get("lyrics"); hit = up
            if hit: vsongs.append((r, hit, key)); break
    lines = ["ASH STU - LYRICS", "", "The words to the " + str(len(songs)) + " songs in the Songs folder of this press kit, in its order" + (", then to the songs of its " + str(len(vsongs)) + " live videos." if vsongs else ".")]
    lines += [""]
    for ri, ti, r, t in songs:
        words = [(x or "").strip() for _, x in ((lyr.get(t["file"]) or {}).get("lines") or [])]
        words = [w for w in words if w]
        lines += ["", "=" * 40, t["title"].upper(), "From " + r["name"] + (" (" + year_of(r) + ")" if year_of(r) else ""), "=" * 40, ""]
        lines += words or ["(Instrumental)"]
        lines += [""]
    if vsongs:
        lines += ["", "", "LIVE VIDEOS", "-" * 40, ""]
        for r, t, key in vsongs:
            words = [(x or "").strip() for _, x in ((lyr.get(key) or {}).get("lines") or [])]
            words = [w for w in words if w]
            lines += ["", "=" * 40, t["title"].upper(), "From " + r["name"] + (" (" + year_of(r) + ")" if year_of(r) else "") + ", seen in the live video", "=" * 40, ""]
            lines += words or ["(Instrumental)"]
            lines += [""]
    lines += ["", "-" * 40, "Ash Stu  -  " + KIT_FACTS["site"], ""]
    F = KIT_FACTS
    fs = ["ASH STU - FACT SHEET", "", "ash stu is a " + F["pitch"][0].lower() + F["pitch"][1:], "",   # (a whole sentence, as the site's bio says it: owner, 2026-12-15, "polish the fact sheet")
          "Artist:              ash stu", "Formerly known as:   " + F["aka"], "From:                " + F["from"], "",
          "Booking and press:   " + F["email"], "Website:             " + F["site"], ""]
    # the artist's own pages (what a booker or writer looks up first), read from the site's "sameAs" list in
    # index-src.html so the two never drift apart; one line per service (the first link wins)
    _sa = re.search(r'"sameAs"\s*:\s*\[(.*?)\]', open(os.path.join(ROOT, "index-src.html"), encoding="utf-8").read(), re.S)
    _pages = {}
    for _u in re.findall(r'"(https?://[^"]+)"', _sa[1] if _sa else ""):
        _lb = next((lb for dom, lb in (("music.apple.com", "Apple Music"), ("open.spotify.com", "Spotify"), ("music.youtube.com", "YouTube Music"),
                                        ("youtube.com", "YouTube"), ("deezer.com", "Deezer"), ("substack.com", "Substack"), ("patreon.com", "Patreon"),
                                        ("instagram.com", "Instagram"), ("tiktok.com", "TikTok"), ("bandcamp.com", "Bandcamp"), ("facebook.com", "Facebook"))
                    if dom in _u), None)
        if _lb and _lb not in _pages: _pages[_lb] = _u
    if _pages:
        fs += ["", "ARTIST PAGES", "-" * 40, ""] + [f"{lb + ':':<21}{u}" for lb, u in _pages.items()] + [""]
    fs += ["", "RELEASES", "-" * 40]
    for r in rels:
        n_out, n_soon = len(r.get("tracks") or []), len(r.get("upcoming") or [])
        line = r["name"] + "  -  " + (r.get("type") or "Album").lower() + ", " + (date_of(r) or "date to come")
        line += f", {n_out} songs" if not n_soon else f", {n_out} of its {n_out + n_soon} songs released so far"
        fs += ["", line]
        for key, label in (("apple", "Apple Music"), ("spotify", "Spotify"), ("ytmusic", "YouTube Music"), ("deezer", "Deezer")):
            if r.get(key): fs.append(f"  {label + ':':<16}{r[key]}")
    _w = max([len(t["title"] + " - " + r["name"] + ".mp3") for _, _, r, t in songs] or [0]) + 3
    # IN THIS PRESS KIT (owner, 2026-12-04: "polish the formatting of all of the documents. ensure they are perfect in
    # every detail"): the four groups in the order the kit shows them - documents, songs, videos, photos - each under a
    # short heading of the same pattern ("Songs folder: 3 songs (MP3), ...:"), each file on its own line with its detail
    # at the right.
    _docs = [("Ash Stu - Fact Sheet.txt", "This file"),
             ("Ash Stu - Lyrics.txt", "The words to the " + str(len(songs)) + " songs" + (" and the live videos" if vsongs else ""))]
    _dw = max(len(n) for n, _ in _docs) + 3
    fs += ["", "", "IN THIS PRESS KIT", "-" * 40, "",
           "Documents: " + str(len(_docs)) + " text files (TXT):", *["  " + n.ljust(_dw) + d for n, d in _docs], "",
           "Songs folder: " + str(len(songs)) + " songs (MP3), with the year and length:",
           *["  " + (t["title"] + " - " + r["name"] + ".mp3").ljust(_w) + ", ".join(x for x in (year_of(r) or "", length(t["file"]) or "") if x) for _, _, r, t in songs], ""]
    _photo_lines = ["Photos folder: " + str(len(photos)) + " photographs (PNG), with photo credits:", *["  " + (f.ljust(max(map(len, photos)) + 3) + (_kit_label(f) if f in _KIT_LABEL else "")).rstrip() for f in photos], ""]
    for _who, _url in PHOTOGRAPHERS.items():
        if _url and any(_KIT_CREDIT.get(f) == _who for f in photos): _photo_lines += [_who + ", photographer: " + _url, ""]
    vids = []
    _vl = {v["title"]: v for v in _json.load(open(os.path.join(ROOT, "videos.json"), encoding="utf-8"))}
    for title in KIT_VIDEOS:
        v = _vl.get(title)
        if not v: continue
        try:
            from mutagen.mp4 import MP4
            n = round(MP4(os.path.join(ROOT, v["file"])).info.length); ln = f"{n // 60}:{n % 60:02d}"
        except Exception: ln = ""
        _vb = os.path.getsize(os.path.join(ROOT, v["file"]))
        _hit = next(((r, t) for r in rels for t in (r.get("tracks") or []) + (r.get("upcoming") or []) if t["title"].lower() == title.lower()), None)   # (the release its song is from)
        _rel = _hit[0]["name"] if _hit else ""   # (the album it is on, or will be on)
        _soon = bool(_hit) and not any(t is _hit[1] for t in (_hit[0].get("tracks") or []))   # (not out yet: "unreleased")
        _lk = (_hit[1].get("file") or _hit[1].get("lyrics") or "") if _hit else ""   # (its words, as on the release: never the video's captions)
        vids.append({"title": title, "from": _rel, "soon": _soon, "lyricsKey": _lk, "length": ln, "youtube": v.get("youtube", ""), "thumb": v.get("thumb", ""), "note": KIT_VIDEO_NOTE,
                     "file": v["file"], "size": f"{_vb / 1048576:.0f} MB"})
    if vids:
        _vw = max(len(v["title"] + " - Ash Stu (Live).mp4") for v in vids) + 3
        fs += ["Videos folder: " + str(len(vids)) + " live videos (MP4), with the length:"]
        for v in vids:
            fs += ["  " + (v["title"] + " - Ash Stu (Live).mp4").ljust(_vw) + ", ".join(x for x in (v["note"].lower(), v["length"]) if x)]   # (no stray comma when there is no note)
        fs += [""]
        for v in vids:   # (in the ZIP too: owner's request)
            files.append({"path": KIT_TOP + "Videos/" + v["title"] + " - Ash Stu (Live).mp4", "src": v["file"], "type": "video"})
    fs += _photo_lines   # (the photos last, as in the kit)
    fs += ["Free to use for booking, press and promotion of ash stu.", ""]   # (the artist's name as written everywhere else in the sheet)
    texts = {"Ash Stu - Fact Sheet.txt": fs, "Ash Stu - Lyrics.txt": lines}
    for name, body in texts.items():
        data = "\r\n".join(body).encode("utf-8-sig")   # (the mark at the start tells every browser and editor it is UTF-8)
        dst = os.path.join(KIT_DIR, name)
        if not (os.path.exists(dst) and open(dst, "rb").read() == data):
            open(dst, "wb").write(data); print("Press kit: wrote " + name)
        files.append({"path": KIT_TOP + name, "src": "Images/press-kit/" + name, "type": "text"})
    for f in photos:
        dims = None
        with open(os.path.join(KIT_DIR, f), "rb") as fh: hd = fh.read(24)
        if hd[:8] == b"\x89PNG\r\n\x1a\n": dims = [int.from_bytes(hd[16:20], "big"), int.from_bytes(hd[20:24], "big")]
        files.append({"path": KIT_TOP + "Photos/" + f, "src": "Images/press-kit/" + f, "type": "photo", "thumb": ("Images/embedded/" + _KIT_THUMB[f]) if f in _KIT_THUMB else "", "dims": dims, "view": _kit_view_copy(f),
                      **({"label": True} if f in _KIT_LABEL else {}), **({"credit": _KIT_CREDIT[f], "creditUrl": PHOTOGRAPHERS.get(_KIT_CREDIT[f], "")} if f in _KIT_CREDIT else {})})
    for f in files:
        f["name"] = f["path"].rsplit("/", 1)[1]; f["ext"] = f["name"].rsplit(".", 1)[1].upper()
        n = size(f["src"]); f["bytes"] = n; f["size"] = fmt(n); f["mb"] = round(n / 1048576, 1)
    # (when the kit last changed: the last commit that touched its files or the songs list here; a file's own date is
    # useless, since a fresh copy of the repository dates every file to the moment it was copied)
    try:
        import subprocess as _sp2
        _upd = _sp2.run(["git", "log", "-1", "--format=%cs", "--", "Images/press-kit", "releases.json"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    except Exception: _upd = ""
    return {"top": KIT_TOP, "files": files, "bytes": sum(f["bytes"] for f in files), "facts": KIT_FACTS,
            "updated": _upd or time.strftime("%Y-%m-%d"), "videos": vids}
_sp.run([sys.executable, os.path.join(ROOT, "scripts", "image_credits.py")], cwd=ROOT, check=True)   # (every picture's own details, before the kit counts its files' sizes)
_kitdata = _press_kit()
_sp.run([sys.executable, os.path.join(ROOT, "scripts", "image_credits.py")], cwd=ROOT, check=True)   # (and the viewer copies the kit has just made)
html = html.replace("__KIT_MB__", str(max(1, round(_kitdata["bytes"] / 1048576))))
html = html.replace("__KIT_JSON__", json.dumps(_kitdata, separators=(",", ":")).replace("</", "<\\/"))

# strip HTML comments + indentation, collapse blank lines
html = re.sub(r"<!--(?!\[).*?-->", "", html, flags=re.S)
html = "\n".join(l.strip() for l in html.split("\n") if l.strip())

open("index.html", "w").write(html)
print(f"\nWrote index.html: {len(html)//1024}KB")

# Delete hashed bundles from earlier builds (anything index.html no longer
# loads), so old builds don't pile up and weigh down every deploy.
_keep = set(re.findall(r"(?:main|styles|kinetic|psyche)\.[0-9a-f]{8}(?:\.min)?\.(?:js|css)", html))
_old = [f for f in os.listdir(".") if re.fullmatch(r"(?:main|styles|kinetic|psyche)\.[0-9a-f]{8}(?:\.min)?\.(?:js|css)", f) and f not in _keep]
for f in _old: os.remove(f)
if _old: print(f"Removed {len(_old)} old build file(s)")
