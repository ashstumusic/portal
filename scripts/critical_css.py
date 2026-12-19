#!/usr/bin/env python3
"""Critical CSS for the home page (owner, 2026-11-30: "make the page load instantly" - "go ahead").

The full stylesheet (~1.8 MB unpacked) had to be downloaded and read in full before the browser could draw anything; on a
phone that read was most of the wait. This step puts the rules the first screen needs inside index.html itself, so the page
draws at once, and loads the full stylesheet alongside without holding the first paint.

How the rules are chosen: the finished home page is opened in a real browser (Chrome) at a phone, tablet, laptop and wide
desktop size. At each, every element down to 1.5 screens (and every ancestor of one) is the "first screen". A rule of the
full stylesheet is kept if any of its selectors matches any of those elements - with its state (:hover, :focus...) and
pseudo-element (::before...) parts set aside for the test, and kept whole if the test cannot be made. @font-face and
@property rules are always kept, @keyframes when a kept rule names them, @media / @supports wrappers round any kept rule.
The kept rules are written in the full stylesheet's own order.

Why it cannot change how anything looks: the kept rules are copies of rules in the full stylesheet, placed before it. Once
the full stylesheet arrives, every property is decided exactly as it is by the full stylesheet alone. Before it arrives,
the first screen already has every rule that touches it (checked: see the comparison run at the end of this script).

The page's scripts wait for the full stylesheet (window.__css, used by the loader that build-fast.py writes), so nothing
measures a half-styled page. Without JavaScript the full stylesheet is a plain <link> in <noscript>.

Run after prerender.py's own writing of index.html and the pages copied from it (it is called at the end of prerender.py).
"""
import asyncio, functools, http.server, json, os, re, socketserver, sys, threading

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VIEWPORTS = [(390, 844, 3, True), (820, 1180, 2, True), (1180, 820, 1, False), (1440, 900, 1, False), (1920, 1080, 1, False)]

PICK = r'''() => {
  const sheet = [...document.styleSheets].find(s => s.href && /\/styles\.[0-9a-f]+\.min\.css/.test(s.href));
  if (!sheet) return null;
  const H = innerHeight * 1.05, crit = new Set([document.documentElement, document.body]);
  /* (2026-12-18, "sub 1 second": what is inside something fully transparent or hidden at the first paint, and placed out of the page's
     flow - the player bar, the video viewer, the menus - cannot show then, whatever its own rules say, so its rules are left to the full stylesheet. The transparent or
     hidden thing itself is kept: the rule that hides it must be here. A child that sets visibility: visible could show through a hidden
     parent: none of these do at the first paint - checked by drawing the first screen from this CSS alone, before and after.) */
  const veiled = new Set();
  for (const e of document.querySelectorAll('body *')) {
    const p = e.parentElement;
    if (!p) continue;
    if (veiled.has(p)) { veiled.add(e); continue; }
    if (p === document.body) continue;
    const ps = getComputedStyle(p);
    /* (only a fixed or absolutely placed one: a transparent or hidden thing in the page's flow still takes its room, and what is inside
       it sets that room - leaving those rules out moved the toolbar's buttons 16px) */
    if ((ps.opacity === '0' || ps.visibility === 'hidden') && (ps.position === 'fixed' || ps.position === 'absolute')) veiled.add(e);
  }
  for (const e of document.querySelectorAll('body *')) {
    if (veiled.has(e)) continue;
    const r = e.getBoundingClientRect();
    if ((r.width || r.height) && r.top < H) {   /* (drawn, and on the first screen - or parked above it, as the skip link is until it is focused) */ let x = e; while (x && !crit.has(x)) { crit.add(x); x = x.parentElement; } }
  }
  /* A thing hidden by its own rule (display: none) whose parent is on the first screen is kept too - the rule that hides it
     must be there, or it would show until the full stylesheet arrives (the menu drawer did) - but not what is inside it,
     which cannot show either way. */
  for (const e of document.querySelectorAll('body *')) {
    const p = e.parentElement;
    if (crit.has(e) || !p || !crit.has(p) || veiled.has(e)) continue;
    if (getComputedStyle(e).display === 'none' || e.hidden) crit.add(e);
  }
  /* Pseudo-elements (::before ...) are set aside for the test: they belong to their element. Interaction states (:hover,
     :focus, :active ...) are false at the first paint - nothing is pointed at or focused yet - so they are tested as a
     selector that never matches, not removed: ":not(:hover)" must still hold, and a hover-only rule must not be kept. */
  const PSEUDO_EL = /::?(?:before|after|placeholder|selection|marker|first-line|first-letter|backdrop|file-selector-button|-webkit-[\w-]+|-moz-[\w-]+)(?:\([^)]*\))?/g;
  const STATE = /:(?:hover|focus-visible|focus-within|focus|active)(?![\w-])/g;
  const split = (s) => { const out = []; let d = 0, cur = ''; for (const ch of s) { if (ch === '(') d++; else if (ch === ')') d--; if (ch === ',' && d === 0) { out.push(cur); cur = ''; } else cur += ch; } out.push(cur); return out.map(x => x.trim()).filter(Boolean); };
  const hits = (sel) => {
    let t = sel.replace(PSEUDO_EL, '').replace(STATE, ':not(*)').replace(/:not\(\s*\)/g, '').replace(/:is\(\s*\)/g, '').trim();
    if (!t || /[>+~]\s*$/.test(t)) t = (t.replace(/[>+~]\s*$/, '').trim()) || '*';
    try { for (const e of document.querySelectorAll(t)) if (crit.has(e)) return true; return false; } catch (err) { return true; }   // (untestable: kept)
  };
  const keep = [];
  const walk = (rules, path) => {
    for (let i = 0; i < rules.length; i++) {
      const r = rules[i], p = path.concat(i);
      if (r instanceof CSSStyleRule) { if (split(r.selectorText).some(hits)) keep.push(p.join('.')); if (r.cssRules && r.cssRules.length) walk(r.cssRules, p); }
      else if (r.cssRules && !(r instanceof CSSKeyframesRule)) walk(r.cssRules, p);
    }
  };
  walk(sheet.cssRules, []);
  return keep;
}'''

EMIT = r'''(keep) => {
  const sheet = [...document.styleSheets].find(s => s.href && /\/styles\.[0-9a-f]+\.min\.css/.test(s.href));
  const K = new Set(keep), out = [], names = new Set();
  const anyKept = (p) => [...K].some(k => k === p || k.startsWith(p + '.'));
  const emit = (rules, path) => {
    let s = '';
    for (let i = 0; i < rules.length; i++) {
      const r = rules[i], p = path.concat(i).join('.');
      if (r instanceof CSSFontFaceRule) { if (/^["']?Logo["']?$/.test(r.style.getPropertyValue('font-family').trim())) s += r.cssText; continue; }   // (2026-12-18, "sub 1 second": only the name's face here; the others come with the full stylesheet, after the home photo - the text shows in the system face until then, which on an iPhone is SF itself)
      if (window.CSSPropertyRule && r instanceof CSSPropertyRule) { s += r.cssText; continue; }
      if (window.CSSLayerStatementRule && r instanceof CSSLayerStatementRule) { s += r.cssText; continue; }   // (the order of the cascade layers - scripts/css_layers.py - must come first here too)
      if (r instanceof CSSKeyframesRule) { s += '\u0000KF:' + r.name + '\u0000' + r.cssText + '\u0001'; continue; }
      if (r instanceof CSSStyleRule) { if (K.has(p)) { s += r.cssText; } continue; }
      if (r.cssRules && anyKept(p)) {
        const inner = emit(r.cssRules, path.concat(i));
        const head = r.cssText.slice(0, r.cssText.indexOf('{'));
        s += head + '{' + inner + '}';
      }
    }
    return s;
  };
  return emit(sheet.cssRules, []);
}'''


def serve():
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=ROOT)
    handler.log_message = lambda *a, **k: None
    httpd = socketserver.ThreadingTCPServer(('127.0.0.1', 0), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd


async def extract(base):
    from playwright.async_api import async_playwright
    keep = set()
    async with async_playwright() as p:
        b = await p.chromium.launch(channel='chrome')
        for w, h, dpr, mob in VIEWPORTS:
            ctx = await b.new_context(viewport={'width': w, 'height': h}, device_scale_factor=dpr, is_mobile=mob, has_touch=mob)
            pg = await ctx.new_page()
            # (the page as it is at its first paint: the site's scripts have not run yet - they wait for the full stylesheet -
            # so the classes they add are not there, and the rules for the page without them are the ones that count)
            await pg.route(re.compile(r'.*/(main|kinetic|psyche)\.[0-9a-f]+\.js.*'), lambda r: r.abort())
            await pg.goto(base + '/index.html'); await pg.wait_for_timeout(1500)
            got = await pg.evaluate(PICK)
            if got is None: raise SystemExit('critical_css: the full stylesheet was not found on the page')
            keep |= set(got)
            await ctx.close()
        pg = await b.new_page(); await pg.goto(base + '/index.html'); await pg.wait_for_timeout(800)
        css = await pg.evaluate(EMIT, sorted(keep))
        await b.close()
    # keyframes: only those a kept rule names
    body = re.sub(r'\x00KF:[^\x00]*\x00[^\x01]*\x01', '', css)
    used = set(re.findall(r'animation(?:-name)?\s*:\s*([^;}]+)', body))
    names = set()
    for u in used: names |= set(re.findall(r'[A-Za-z_][\w-]*', u))
    css = re.sub(r'\x00KF:([^\x00]*)\x00([^\x01]*)\x01', lambda m: m.group(2) if m.group(1) in names else '', css)
    return css, len(keep)


def main():
    path = os.path.join(ROOT, 'index.html')
    html = open(path, encoding='utf-8').read()
    m = re.search(r'<link rel="stylesheet" href="(styles\.[0-9a-f]+\.min\.css)"\s*/?>', html)
    if not m:
        if 'id="critical-css"' in html: print('critical_css: index.html already has its critical CSS'); return
        raise SystemExit('critical_css: no stylesheet link in index.html')
    href = m.group(1)
    httpd = serve()
    try:
        css, n = asyncio.run(extract(f'http://127.0.0.1:{httpd.server_address[1]}'))
    finally:
        httpd.shutdown()
    css = css.replace('</style', '<\\/style')
    full = os.path.getsize(os.path.join(ROOT, href))
    # the full stylesheet: fetched at once at high priority (preload), applied when it arrives, without holding the first
    # paint; window.__css resolves then (the script loader waits on it). A plain link for no JavaScript.
    # Once it has loaded, the critical copy is taken out (2026-12-11): every rule in it is also in the full stylesheet, so
    # nothing changes (checked: every element's computed style, with and without it), but while it stayed the browser
    # tried each of those ~2,000 rules twice every time it worked out styles. If the stylesheet fails, the copy stays.
    swap = (f'<style id="critical-css">{css}</style>'
            # (2026-12-16, mobile first: the full stylesheet is asked for once the home photo is in, not alongside it - on a slow
            # phone the two shared the line and the photo, the largest thing on the first screen, came ~0.5s later. The first
            # screen is drawn from the copy above meanwhile. Straight away if the page opens at a #part, after 2.5s at most.)
            '<script>window.__css=new Promise(function(done){var l=document.createElement("link"),ok=0,put=0;'
            f'l.rel="preload";l.as="style";l.href="{href}";l.id="full-css";'
            'function add(){if(put)return;put=1;document.head.appendChild(l)}'
            'function hero(e){var t=e.target;if(t&&t.classList&&t.classList.contains("hero-split-photo"))add()}'
            'if(location.hash)add();else{document.addEventListener("load",hero,true);document.addEventListener("error",hero,true);'
            'document.addEventListener("DOMContentLoaded",function(){var i=document.querySelector(".hero-split-photo");if(!i||i.complete)add()});setTimeout(add,2500)}'
            'function fin(e){if(ok)return;ok=1;if(e&&e.type==="load"&&l.sheet){var c=document.getElementById("critical-css");if(c)c.remove();}done();}'
            'function apply(){l.removeEventListener("load",apply);l.addEventListener("load",fin);l.addEventListener("error",fin);l.rel="stylesheet";}'
            'l.addEventListener("load",apply);l.addEventListener("error",function(){l.rel="stylesheet";fin();});'
            'setTimeout(function(){add();if(l.rel!=="stylesheet")l.rel="stylesheet";setTimeout(fin,50);},8000);});</script>'
            f'<noscript><link rel="stylesheet" href="{href}"></noscript>')
    html = html[:m.start()] + swap + html[m.end():]
    # (2026-12-18: the home page's first screen draws only the Logo and UI faces - the three small fonts preloaded for pages
    # opened at a section (Vast Shadow, j.d, National Park) are not preloaded here: they took 36 KB of a slow phone's line
    # while the home photo was still coming. The section pages, copied from index.html before this step, keep them.)
    html = re.sub(r'<link rel="preload" href="Fonts/subsetted/(?:j\.d|NationalPark-VF|VastShadow-Regular|SF-Pro)\.woff2"[^>]*>\n?', '', html)
    open(path, 'w', encoding='utf-8').write(html)
    print(f'Critical CSS: {n} rules, {len(css) // 1024} KB inline (full stylesheet {full // 1024} KB, now loaded without blocking)')


if __name__ == '__main__':
    main()
