#!/usr/bin/env python3
"""Stress test: tries to break the site and prints PASS/FAIL per check (exit 1 on any FAIL).

  python3 scripts/stress.py              every check, against the built site served from this folder
  python3 scripts/stress.py errors keys  only the named checks
  URL=https://ashstu.art/ python3 scripts/stress.py   against the live site

Checks (each one was written for a bug class the site really had - CLAUDE.md lists them):
  errors   every state at 320-2560px: no console error, no page error, no failed request
  layout   no sideways scroll; toolbar buttons and logo inside the bar; first screen shows the name and Listen; a resize storm mid-glide
  hammer   rapid repeated presses on every kind of toggle and toolbar pop-up: state, labels and layout end consistent, nothing left behind
  network  data, stylesheet, scripts, fonts or images failing or slow; the connection lost after loading: errors said, presses not lost
  inputs   hostile search and contact-form input: no error, nothing injected, form never sent; shows.json (dormant): mistakes stop
           the build, a filled list renders escaped and named at 320 and 1440px, past dates and an empty list leave no trace
  keys     keyboard only: Tab reaches the toggles, Enter opens, Escape closes dialogs, focus returns to the opener
  links    every file a page, stylesheet, content file or script names is published; deep links and odd/malformed addresses; the lock screen's picture on a video's, a song's and an album's own page loads
  media    fast play/pause/next/previous, a song ending, a song file missing, the video viewer opened and shut fast,
           every press kit song's cover its own album's after a swipe, mouse drag, Next or Previous (player, small bar, lock screen),
           the progress dot and line on the small bar and in the player follow the song on every frame with no glide
  storage  saved settings that throw, are full, or hold garbage/null/markup; the content file arriving as an error page, cut short or empty
  failures contact form send failing/refused/working, a video file missing, the press kit's files missing: each says so, nothing left busy
  flows    every song, album and video title found by search; a search for a song leads to it; a phone turned sideways and back with an album open; frozen mid-glide; Back and Forward;
           Music shut by its own Close shuts its album; a # changed (Back, Forward, typed) with a section open above lands on its section; an album's Play leaves the albums as they are; a shut section's picture strip filled on 7 loads (phone, desktop, slow)
  bounce   each album opened and shut at 4 sizes, at normal and 4x slowed CPU: every Listen-on row and button row moves one way only, never after
  shift    the pressed control (album, section, lyrics, press kit) stays put opening and shutting; on a phone an album's Listen-on row and buttons keep
           their place against its bar; a shut album never changes while another opens; an album opened and shut is exactly as it was (9 sizes);
           an album open while the window is resized ends exactly as one opened at the new size; streaming logos and names level along each row;
           a toggle's colour change is one fade, never painted twice under it nor snapping at its end; the hero photo's strip the same on every load;
           a song's lyrics open keep the rows' spacing; reduced motion and Effects off end where the glides do; a window resized with lyrics open
           ends as a fresh load
  scroll   right after a press, PageDown, arrows, End, a wheel and a finger swipe move the page and it stays moved; Home (logo, Tools menu) lands at exactly 0 from any moment
  pages    no function nothing calls; the site's one-sentence description, JSON-LD, titles, h1s, canonicals, sitemap and robots.txt (seo_signals);
           every published page at 320 and 2560px: no error or failed fetch, no sideways scroll, alt on every picture, a name on every button,
           no axe-core accessibility violation (an open album's line spacing was locked against a reader's own text spacing);
           no credit over any picture (every page, every photo in the press kit's viewer);
           a page opened at an album or song shown by 2.5s from the tap (4x CPU), its cover the first picture fetched, before the scripts and the unseen home photo;
           a video's page opened 8 times: every viewer header button one 44px tile on one line
Needs: playwright for Python and Google Chrome.
"""
import functools, http.server, json, os, re, socketserver, sys, threading, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GPU = ['--autoplay-policy=no-user-gesture-required', '--enable-gpu', '--ignore-gpu-blocklist', '--use-angle=vulkan', '--enable-features=Vulkan',
       '--disable-renderer-backgrounding', '--disable-background-timer-throttling']
PHONES = [(320, 568), (360, 740), (375, 667), (390, 844)]
DESKS = [(1440, 900), (1920, 1080), (2560, 1440)]
# (owner, 2026-12-22: "dont obstruct any image with its credit": every credit shown clear of every picture shown)
CREDIT_CLEAR = """() => { const vis = e => { const r = e.getBoundingClientRect(); return r.width > 1 && r.height > 1 && getComputedStyle(e).visibility !== 'hidden' ? r : null; };
  const ims = [...document.images].map(vis).filter(Boolean), bad = [];
  document.querySelectorAll('.photo-credit').forEach(c => { const r = vis(c); if (!r) return;
    if (ims.some(i => Math.min(r.right, i.right) - Math.max(r.left, i.left) > .5 && Math.min(r.bottom, i.bottom) - Math.max(r.top, i.top) > .5)) bad.push('a credit covers a picture: ' + c.textContent.trim()); });
  return bad; }"""
IGNORE = re.compile(r'favicon|google-analytics|googletagmanager|youtube\.com|ytimg|doubleclick|formsubmit|formspree')


def serve():
    class Q(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a): pass
        def handle(self):
            try: super().handle()
            except (ConnectionResetError, BrokenPipeError): pass
    socketserver.ThreadingTCPServer.allow_reuse_address = True
    httpd = socketserver.ThreadingTCPServer(('127.0.0.1', 0), functools.partial(Q, directory=ROOT))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd, f'http://127.0.0.1:{httpd.server_address[1]}/'


class Page:
    """A page with every console error, page error and failed request collected."""
    def __init__(self, br, url, w, h, mob=None, block=None, slow=None):
        mob = w < 768 if mob is None else mob
        self.ctx = br.new_context(viewport={'width': w, 'height': h}, device_scale_factor=2 if mob else 1, is_mobile=mob, has_touch=mob)
        self.pg = self.ctx.new_page(); self.errs = []; self.url = url; self.w, self.h, self.mob = w, h, mob
        self.pg.on('console', lambda m: self.errs.append('console: ' + m.text[:200]) if m.type == 'error' and not IGNORE.search(m.text) else None)
        self.pg.on('pageerror', lambda e: self.errs.append('pageerror: ' + str(e)[:200]))
        def failed(r):
            if IGNORE.search(r.url) or (block and re.search(block, r.url)): return
            f = r.failure or ''
            if 'ERR_ABORTED' in f and re.search(r'\.(mp4|webm|m4a|mp3)(\?|$)', r.url): return   # (a media fetch the page itself stopped)
            self.errs.append(f'requestfailed: {r.url[-80:]} {f}')
        self.pg.on('requestfailed', failed)
        self.pg.on('response', lambda r: self.errs.append(f'http {r.status}: {r.url[-80:]}') if r.status >= 400 and not IGNORE.search(r.url) and not (block and re.search(block, r.url)) else None)
        if block: self.pg.route(re.compile(block), lambda r: r.abort())
        if slow:
            c = self.ctx.new_cdp_session(self.pg); c.send('Network.enable')
            c.send('Network.emulateNetworkConditions', {'offline': False, 'latency': 150, 'downloadThroughput': 1.6e6 / 8, 'uploadThroughput': 750e3 / 8})
            c.send('Emulation.setCPUThrottlingRate', {'rate': 4})
        self.pg.route(re.compile(r'formsubmit|formspree|/contact-send'), lambda r: r.fulfill(status=200, body='{"success":"true"}', content_type='application/json'))

    def go(self, path='', ready=True, wait=1500):
        self.pg.goto(self.url + path, wait_until='load', timeout=60000)
        if ready: self.pg.wait_for_function('!!window.openSection', timeout=30000)
        self.pg.wait_for_timeout(wait); return self

    def js(self, s, arg=None): return self.pg.evaluate(s, arg) if arg is not None else self.pg.evaluate(s)

    def scroll_to(self, sel):
        """Brings the first match to the middle of the window the way a visitor does (a wheel turn), then waits for the page to be still.
        (A script's own scroll is not a visitor's: the page holds a pressed thing in place for a moment and rightly undoes it.)"""
        for i in range(4):
            dy = self.js("(s)=>{const b=document.querySelector(s);if(!b)return null;const q=b.getBoundingClientRect();return q.top+q.height/2-innerHeight/2}", sel)
            if dy is None: return False
            if abs(dy) < 8: break
            self.pg.mouse.move(self.w / 2, self.h / 2); self.pg.mouse.wheel(0, dy)
            self.js("new Promise(r=>{let n=0,y=scrollY;const f=()=>{if(Math.abs(scrollY-y)<1)n++;else{n=0;y=scrollY}if(n>4)r();else requestAnimationFrame(f)};f()})")
        return True

    def press(self, sel, wait=900):
        """A real press (finger or mouse) at the middle of the first match, scrolled into view first."""
        if not self.scroll_to(sel): return False
        self.pg.wait_for_timeout(150)
        xy = self.js("(s)=>{const b=document.querySelector(s);const q=b.getBoundingClientRect();return q.width?[q.x+q.width/2,q.y+q.height/2]:null}", sel)
        if not xy: return False
        (self.pg.touchscreen.tap if self.mob else self.pg.mouse.click)(*xy)
        self.pg.wait_for_timeout(wait); return True

    def close(self): self.ctx.close()


PARTS = """() => [...document.querySelectorAll('#releases-grid > .rel-card')].map(c => [c, ...c.querySelectorAll(':scope > *, :scope > * > *')].map(e =>
  ['translate', 'transform', 'clip-path', 'opacity', 'height', 'visibility'].map(k => e.style.getPropertyValue(k)).join('|') + '#' + Math.round(e.getBoundingClientRect().height)).join(';'))"""

STATE = """() => {
  const q = (s) => [...document.querySelectorAll(s)];
  const bad = [];
  /* a toggle's word, aria-expanded and what it opens agree */
  for (const b of q('#releases-grid .rel-tl-toggle')) { const c = b.closest('.rel-card'), open = c.classList.contains('tracks-open'), tl = c.querySelector(':scope > .rel-tracklist');
    if ((b.getAttribute('aria-expanded') === 'true') !== open) bad.push('album aria-expanded ' + b.getAttribute('aria-expanded') + ' vs open ' + open);
    if (tl && open !== (getComputedStyle(tl).display !== 'none' && tl.getBoundingClientRect().height > 20)) bad.push('album tracklist shown ' + !open); }
  for (const b of q('.sec-toggle[aria-expanded]')) { const s = b.closest('section'), open = s.classList.contains('sec-open');
    if ((b.getAttribute('aria-expanded') === 'true') !== open) bad.push(s.id + ' aria-expanded vs open'); }
  for (const b of q('button.rel-lyrics-toggle')) { if (b.closest('.fold-ghost') || (b.closest('.rel-card') && !b.closest('.rel-card').classList.contains('tracks-open') && !b.closest('#epk'))) continue; const L = b._lyr || b.closest('.rel-track-wrap')?.querySelector('.rel-lyrics'); if (!L) continue;
    const open = b.classList.contains('open'), h = L.getBoundingClientRect().height;
    if (open !== (b.getAttribute('aria-expanded') === 'true')) bad.push('lyrics aria vs class');
    if (open && h < 30 && !b.closest('.rel-card.lyrics-pane')) bad.push('lyrics open but ' + Math.round(h) + 'px'); if (!open && h > 2 && !b.closest('.rel-card.lyrics-pane')) bad.push('lyrics shut but ' + Math.round(h) + 'px'); }
  /* nothing a glide made is left behind */
  for (const s of ['.fold-ghost', '.xf-ghost', '.btn-was', '.fold-skin', '.fold-now', '.glide']) if (q(s).length) bad.push('left behind: ' + s + ' x' + q(s).length);
  if (document.documentElement.classList.contains('press-wait')) bad.push('press-wait stuck');
  if (document.body.style.overflow === 'hidden' && !document.querySelector('dialog[open], .open[role=dialog], .lb-open, .fs-player.open')) bad.push('body scroll locked with nothing open');
  const sw = document.documentElement.scrollWidth; if (sw > innerWidth + 1) bad.push('sideways scroll ' + sw + ' > ' + innerWidth);
  return bad;
}"""

LAYOUT = """() => {
  const bad = [], nav = document.querySelector('.nav'); const nb = nav.getBoundingClientRect();
  for (const e of nav.querySelectorAll('.nav-logo, .nav-links a, .k-settings-btn, .k-search-btn, .k-si--bar, .nav-listen-btn, .nav-toggle, .nav-home')) {
    const r = e.getBoundingClientRect(); if (!r.width || getComputedStyle(e).visibility === 'hidden') continue;
    if (r.top < nb.top - 1 || r.bottom > nb.bottom + 1) bad.push('toolbar part outside the bar: ' + (e.className.baseVal ?? e.className).toString().slice(0, 30) + ' ' + Math.round(r.top) + '-' + Math.round(r.bottom) + ' bar ' + Math.round(nb.top) + '-' + Math.round(nb.bottom));
    if (r.left < -1 || r.right > innerWidth + 1) bad.push('toolbar part off screen sideways: ' + (e.className.baseVal ?? e.className).toString().slice(0, 30));
    if (innerWidth < 768 && (r.width < 44 || r.height < 44) && !e.matches('.nav-logo, .nav-home')) bad.push('phone target under 44px: ' + (e.className.baseVal ?? e.className).toString().slice(0, 30) + ' ' + Math.round(r.width) + 'x' + Math.round(r.height)); }
  const sw = document.documentElement.scrollWidth; if (sw > innerWidth + 1) bad.push('sideways scroll ' + sw + ' > ' + innerWidth);
  const name = document.querySelector('#hero-brand .hero-name, .hero-name'); if (name) { const r = name.getBoundingClientRect(); if (r.right > innerWidth + 1 || r.left < -1) bad.push('name cut off ' + Math.round(r.left) + '..' + Math.round(r.right)); if (r.top > innerHeight) bad.push('name below the first screen'); }
  const ls = [...document.querySelectorAll('.nav-listen-btn, .nav-platforms .nav-platform')].find(e => e.getBoundingClientRect().width > 0);
  if (!ls) bad.push('no Listen on the first screen');
  /* every visible text box inside its card, not spilling sideways */
  const clipped = (e) => { for (let x = e.parentElement; x && x !== document.body; x = x.parentElement) { const o = getComputedStyle(x); if (/hidden|clip/.test(o.overflowX) || o.contain.includes('paint')) return x.getBoundingClientRect().right <= innerWidth + 2; } return false; };
  for (const e of document.querySelectorAll('.rel-card *, .vid-card-wrap *, .contact-card *, #party *')) { const r = e.getBoundingClientRect(); if (!r.width || e.closest('.marquee, [class*=marq], .rel-track-title, .sr-only, svg') || clipped(e)) continue;
    if (r.right > innerWidth + 2 && getComputedStyle(e).position !== 'fixed') { bad.push('spills off screen: ' + (e.className.baseVal ?? e.className).toString().slice(0, 40) + ' right ' + Math.round(r.right)); break; } }
  return bad;
}"""


def check_errors(br, url):
    fails = []
    for w, h in PHONES + DESKS:
        p = Page(br, url, w, h)
        try:
            p.go()
            for sec in ['contact', 'epk', 'music', 'videos']:
                p.js(f"openSection('{sec}')"); p.pg.wait_for_timeout(700)
            p.press('#music .rel-card:nth-of-type(2) .rel-tl-toggle', 1500)
            p.press('#music .rel-card.tracks-open button.rel-lyrics-toggle', 1200)
            p.press('#videos .vid-card-wrap .vid-play, #videos .vid-yt.vid-play, #videos .vid-card-wrap button', 1500)
            p.pg.keyboard.press('Escape'); p.pg.wait_for_timeout(800)
            st = p.js(STATE)
            fails += [f'{w}x{h}: {e}' for e in p.errs + st]
        except Exception as e: fails.append(f'{w}x{h}: crashed: {str(e)[:160]}')
        finally: p.close()
    return fails


ONE_LOOK = """()=>{const bad=[];const ok=/^rgb\\((148, 163, 184|217, 56, 63)\\) 0px 0px 0px 1\\.5px inset$/;
for(const e of document.querySelectorAll('button, a.rel-btn, a.rel-lyrics-toggle, a.contact-email-link, .k-menu-link, .nav-links a, a.home-btn, nav:not(.nav) a, .nav-logo[data-home]')){
  if(e.matches('[data-kind="stream"], .nav-listen-btn, .mp-nav, .fs-lyric, .rel-play-overlay, .vid-card, .settings-row, .k-result, [aria-current], [aria-pressed="true"], [disabled], [aria-disabled="true"], .rel-track, .epk-kind, .about-quote *, .np-left'))continue;
  const r=e.getBoundingClientRect();if(r.width<8||r.height<8||e.closest('[hidden],[inert]'))continue;const cs=getComputedStyle(e);if(cs.visibility==='hidden'||+cs.opacity===0)continue;
  const f=e.querySelector(':scope .nav-home, :scope > .np-open')||e,fs=getComputedStyle(f);
  if(!/^rgba\\(.*, 0\\)$/.test(fs.backgroundColor)||fs.backgroundImage!=='none'||!ok.test(fs.boxShadow))bad.push(((e.innerText||e.getAttribute('aria-label')||e.className)+'').trim().replace(/\\s+/g,' ').slice(0,24)+' ('+fs.backgroundColor+' / '+fs.boxShadow.slice(0,44)+')');}
return [...new Set(bad)]}"""


# (owner, 2026-12-29: "The expand /close buttons all need consistency" - one shape: 44px tall, the picture beside the word, 13px/600 lettering, an 18px picture, 14px either side)
SHAPE_SEL = '.sec-toggle, .epk-show, .rel-tl-toggle, #featured-open, #fs-end, #fs-collapse, .mp-close, #lb-min, .k-palette-close'
SHAPE_SEEN = """[...document.querySelectorAll('Q')].some(e => { const r = e.getBoundingClientRect(); return r.width > 8 && r.height > 8 && getComputedStyle(e).visibility !== 'hidden' && !e.closest('[hidden],[inert]'); })"""
ONE_SHAPE = """(() => { const bad = [];
  for (const e of document.querySelectorAll('%s')) { const r = e.getBoundingClientRect(), cs = getComputedStyle(e); if (r.width < 8 || r.height < 8 || cs.visibility === 'hidden' || e.closest('[hidden],[inert]')) continue;
    const vis = (x) => { const b = x.getBoundingClientRect(); return b.width > 1 && b.height > 1 && getComputedStyle(x).visibility !== 'hidden'; };
    const ico = [...e.querySelectorAll('svg')].find(vis), word = [...e.querySelectorAll('.btn-word, .f-open-word, .rel-tl-word, .rel-tl-label > span')].find(vis);
    const name = ((e.innerText || e.getAttribute('aria-label') || '') + '').trim().replace(/\\s+/g, ' ').slice(0, 20) + ' (' + (e.id || e.className.split(' ').pop()) + ')', why = [];
    if (Math.abs(r.height - 44) > .5) why.push(r.height + 'px tall');
    if (!ico || !word) { bad.push(name + ': no picture or no word'); continue; }
    const ib = ico.getBoundingClientRect(), wb = word.getBoundingClientRect(), ws = getComputedStyle(word);
    if (!(ib.right <= wb.left + .5) || Math.abs((ib.top + ib.bottom) / 2 - (wb.top + wb.bottom) / 2) > 2) why.push('the picture is not beside the word');
    if (Math.abs(wb.left - ib.right - 6) > 1) why.push('gap ' + (wb.left - ib.right).toFixed(1) + 'px');
    if (ws.fontSize !== '13px' || ws.fontWeight !== '600') why.push('word ' + ws.fontSize + '/' + ws.fontWeight);
    if (Math.abs(ib.width - 18) > .5 || Math.abs(ib.height - 18) > .5) why.push('picture ' + ib.width + 'x' + ib.height);
    if (cs.borderTopLeftRadius !== '0px' || cs.borderBottomRightRadius !== '0px') why.push('corners ' + cs.borderRadius);
    if (why.length) bad.push(name + ': ' + why.join(', ')); }
  return [...new Set(bad)]; })()""" % SHAPE_SEL


PAINTING_PLAIN = r"""(() => { const bad = [], m = document.querySelector('dialog.mp[open]'); if (!m || !m.querySelector('dialog.kit-photo.kp-art')) return ['did not open'];
  const cs = (q) => getComputedStyle(m.querySelector(q)), img = m.querySelector('.kp-img').getBoundingClientRect(), cl = m.querySelector('.mp-close').getBoundingClientRect();
  if (!(img.width > 100)) bad.push('the painting is not shown');
  for (const q of ['.kp-frame', '.kp-img']) if (cs(q).borderRadius !== '0px') bad.push(q + ' has rounded corners (' + cs(q).borderRadius + ')');
  if (cs('.mp-title').visibility !== 'hidden') bad.push('the title shows in the bar');
  if (!/^rgba\(.*, 0\)$/.test(cs('.mp-bar').backgroundColor) || !/^rgba\([^)]*, 0\) /.test(cs('.mp-bar').boxShadow)) bad.push('the bar has a band');
  if (!m.querySelector('.kp-meta .kp-label')) bad.push('no label under the painting');
  if (cl.width < 44 || cl.height < 44) bad.push('Close is under 44px');
  if (!(document.getElementById(m.getAttribute('aria-labelledby')) || {}).textContent) bad.push('the window has no name');
  return bad; })()"""

PAINTING_TURN_SET = r"""(() => { const m = document.querySelector('dialog.mp[open]'); if (m) m.style.setProperty('height', '320px', 'important'); })()"""
PAINTING_TURN = r"""(() => { const m = document.querySelector('dialog.mp[open]'); if (!m) return ['did not open'];
  const d = m.getBoundingClientRect(), i = m.querySelector('.kp-img').getBoundingClientRect(), l = m.querySelector('.kp-meta').getBoundingClientRect(), c = m.querySelector('.mp-close').getBoundingClientRect(), bad = [];
  if (Math.abs(d.height - 320) > 1) return ['the window did not take the height set'];
  if (i.top < c.bottom - 1) bad.push('the painting runs under Close');
  if (l.bottom > d.bottom + 1 || i.bottom > l.top + 1) bad.push('the painting and its label do not fit the window (painting ' + Math.round(i.width) + 'x' + Math.round(i.height) + ', label ends ' + Math.round(l.bottom) + ', window ' + Math.round(d.bottom) + ')');
  if (!(i.height > 60) || Math.abs(i.width - i.height) > 2) bad.push('the painting is not whole (' + Math.round(i.width) + 'x' + Math.round(i.height) + ')');
  return bad; })()"""


# (owner, 2026-12-30, a screenshot of the open kit on a phone: "Polish ui also" - a song's Download was lettered 13px beside 12px on a video's, a
# photo's and a document's, and a video's Play was a smaller, bolder triangle than a song's)
KIT_TILES = r"""(() => { const card = document.querySelector('#epk .epk-card'), bad = [], seen = {};
  for (const l of document.querySelectorAll('.epk-shot .epk-shot-label, .rel-track-wrap .art-label')) if (l.getClientRects().length) bad.push('a picture behind a button shows its label on the page: ' + l.textContent.trim().slice(0, 40));
  if (!document.querySelector('.epk-shot .epk-shot-label')) bad.push('the photo rows hold no label for the viewer');
  for (const sh of document.querySelectorAll('.epk-shot')) { const lb = sh.querySelector('.epk-shot-label a'), by = sh.querySelector('.epk-shot-by a'), nm = (sh.querySelector('.epk-shot-name') || {}).textContent; if (by && !by.closest('.epk-shot-name')) bad.push(nm + ': its maker is not beside its name');
    if (!!lb !== !!by) bad.push(nm + ': its maker is ' + (lb ? 'not named on the page' : 'named on the page but not on its label'));
    if (by) { const r = by.getBoundingClientRect(), R = sh.getBoundingClientRect(); if (!r.width || by.textContent !== lb.textContent || by.href !== lb.href) bad.push(nm + ': the maker on the page is not the label\'s, linked the same'); if (r.right > R.right + .5) bad.push(nm + ': the maker\'s name runs out of its row'); if (innerWidth < 768 && r.height < 44) bad.push(nm + ': the maker\'s link is ' + Math.round(r.height) + 'px tall');
      for (const o of sh.querySelectorAll('.epk-shot-btns a')) { const O = o.getBoundingClientRect(); if (r.left < O.right - 1 && O.left < r.right - 1 && r.top < O.bottom - 1 && O.top < r.bottom - 1) bad.push(nm + ': the maker\'s link lies over a button'); } } }
  const word = (b) => { const w = [...b.querySelectorAll('.btn-word, .rtw-play')].find((e) => e.getClientRects().length && !e.closest('.sr-only')); if (!w) return null; const c = getComputedStyle(w); return c.fontSize + '/' + c.fontWeight + '/' + c.lineHeight; };
  const pic = (b) => { const i = b.querySelector('svg'); if (!i) return null; const r = (i.querySelector('path, polygon') || i).getBoundingClientRect(); return Math.round(r.width) + 'x' + Math.round(r.height); };
  for (const b of card.querySelectorAll('.rel-tracklist .rel-track, .epk-vplay, .epk-shot-view, .epk-sheet-read, .epk-file-dl')) { if (!b.getClientRects().length) continue;
    const name = (b.textContent.trim().match(/Play|View|Download/) || [''])[0]; if (!name) continue; const k = word(b) + ' ' + pic(b);
    (seen[name] = seen[name] || {})[k] = (seen[name][k] || 0) + 1; }
  const words = new Set(); for (const n in seen) { const ks = Object.keys(seen[n]); if (ks.length > 1) bad.push('its ' + n + ' buttons differ: ' + ks.join(' | ')); ks.forEach((k) => words.add(k.split(' ')[0])); }
  if (words.size > 1) bad.push('its tiles are lettered differently: ' + [...words].join(' | '));
  if (!Object.keys(seen).length) bad.push('no tiles found');
  return bad; })()"""

LYR_WRAP = r"""(() => { const inner = [...document.querySelectorAll('#music .rel-lyrics-inner')].find(i => !i.closest('.fold-ghost') && i.getBoundingClientRect().height > 40);
  if (!inner) return { err: 'no lyrics were shown' };
  const ls = [...inner.querySelectorAll('.rel-lyric-line')].filter(l => l.textContent.trim()), cs = getComputedStyle(ls[0]), fs = parseFloat(cs.fontSize), wrapMode = inner.classList.contains('lyr-wrap'), bad = [];
  const rows = l => { const r = document.createRange(), m = {}; r.selectNodeContents(l); [...r.getClientRects()].forEach(q => { const y = Math.round(q.top); m[y] = (m[y] || 0) + q.width; }); return Object.values(m); };
  const wrapped = ls.map(l => [l, rows(l)]).filter(x => x[1].length > 1), say = l => '"' + l.textContent.trim().slice(0, 40) + '"';
  if (fs < 12) bad.push('lettered ' + fs + 'px, under 12px');
  const edge = inner.getBoundingClientRect().right; ls.forEach(l => { const r = document.createRange(); r.selectNodeContents(l); if (r.getBoundingClientRect().right > edge + .5) bad.push(say(l) + ' runs past its panel'); });
  if (!wrapMode && wrapped.length) bad.push(say(wrapped[0][0]) + ' wraps in a song sized to fit (' + fs + 'px)');
  if (wrapMode && fs > 12.01) bad.push('lines wrap at ' + fs + 'px, before the song came down to 12px');
  wrapped.filter(x => Math.min(...x[1]) < Math.max(...x[1]) * .45).slice(0, 3).forEach(x => bad.push(say(x[0]) + ' wraps leaving a short row (' + x[1].map(Math.round).join('/') + 'px)'));
  return { fs: fs, wrapped: wrapped.length, wrapMode: wrapMode, bad: bad.slice(0, 4) }; })()"""
# (owner, 2026-12-31: "make a separate line within the same songs row, formatted just like the headshot in the epk")
SONG_ART = r"""(() => { const as = [...document.querySelectorAll('.song-art')], bad = [], R = e => e.getBoundingClientRect(), vis = e => e && e.getClientRects().length > 0;
  if (document.querySelector('.quote-art')) bad.push('the painting itself is on the page, not behind its button');
  /* (owner, 2026-12-31: "If track numbers are on desktop, then they should also be on mobile" - every song of the open album shows its number, ahead of Play, at every width) */
  for (const t of document.querySelectorAll('#music .rel-card.tracks-open .rel-track')) { const n = t.querySelector('.rel-track-num'), p = t.querySelector('.rel-track-word, .rel-track-later'), c = t.closest('.rel-card'); if (!n || !p) continue; const N = R(n), P = R(p), C = R(c);
    if (!vis(n) || N.width < 8 || getComputedStyle(n).visibility === 'hidden' || N.left < C.left || N.right > P.left + 1 || Math.abs((N.top + N.bottom) / 2 - (R(t).top + R(t).bottom) / 2) > 3) { bad.push('track number ' + (n.textContent || '?') + ' does not show ahead of Play (' + [N.left, N.right, P.left, C.left].map(Math.round) + ')'); break; } }
  /* (owner, 2026-12-31: "Refine the tracklist UI on mobile" - on a phone the numbers keep a column of their own: a song's Lyrics, its lyrics and its painting start at Play's edge, never under the number) */
  if (innerWidth <= 600) for (const w of document.querySelectorAll('#music .rel-card.tracks-open .rel-track-wrap')) { const t = w.querySelector('.rel-track'), n = t && t.querySelector('.rel-track-num'); if (!n) continue; const T = R(t), N = R(n);
    for (const e of w.querySelectorAll(':scope > .rel-lyrics-toggle:not(.rel-song-dl), :scope > .rel-lyrics, :scope > .song-art')) if (vis(e) && (Math.abs(R(e).left - T.left) > 1 || R(e).left < N.right)) { bad.push('under track ' + n.textContent + ', ' + e.className.split(' ')[0] + ' does not start at Play\'s edge (' + Math.round(R(e).left) + ' against ' + Math.round(T.left) + ')'); break; } }
  if (as.length !== 1) return bad.concat(['the painting\'s line is on the page ' + as.length + ' times']);
  const a = as[0], w = a.parentNode; if (!w.matches('#music .rel-card.tracks-open .rel-track-wrap') || (w.querySelector('.rel-track-title').textContent || '').trim() !== 'Somewhere, Sometime') return ['the painting\'s line is not in the row of Somewhere, Sometime, or the song\'s name has more after it'];
  const b = a.querySelector('.song-art-view'), B = R(b), play = R(w.querySelector('.rel-track-word')), d = w.querySelector('.rel-song-dl'), cs = getComputedStyle(b), ds = getComputedStyle(d), c = R(w.closest('.rel-card')), nm = a.querySelector('.song-art-name'), N = R(nm), T = R(w.querySelector('.rel-track-title')), phone = innerWidth <= 600;
  if ((b.innerText || '').trim() !== 'View' || !vis(b.querySelector('svg'))) bad.push('the painting\'s button does not show a picture and "View": ' + (b.innerText || '').trim());
  const g = a.querySelector('.song-art-dl'), G = R(g), gs = getComputedStyle(g), D = R(d); for (const e of [b, b.querySelector('.btn-word'), g, g.querySelector('.btn-word')]) if (getComputedStyle(e).textDecorationLine !== 'none') bad.push('the painting\'s ' + e.textContent + ' is underlined');
  if ((g.innerText || '').trim() !== 'Download' || !vis(g.querySelector('svg')) || !/somewhere-sometime-moon\.png$/.test(g.href) || !/Mia Baker/.test(g.download)) bad.push('the painting\'s Download does not show a picture and "Download" and give its PNG');
  if (phone ? Math.abs(G.height - 52) > 1 || (innerWidth >= 360 && Math.abs(G.width - 72) > 1) : Math.abs(G.width - D.width) > 1 || Math.abs(G.height - D.height) > .5) bad.push('the painting\'s Download is not as the song\'s is (' + [G.left, G.width, G.height].map(Math.round) + ')'); /* (owner's screenshot, 2027-01-01, "keep polishing": past phones the tray reaches 6px beyond its buttons, so View lies under Play and its Download under the song's) */ if (phone ? Math.abs(R(a).right - D.right) > 1 : Math.abs(G.right - D.right) > 1 || Math.abs(R(a).right - D.right - 6) > 1) bad.push('the painting\'s Download does not lie under the song\'s (' + [G.right, D.right, R(a).right].map(Math.round) + ')');
  for (const k of ['boxShadow', 'borderRadius', 'backgroundColor', 'color']) if (gs[k] !== ds[k]) bad.push('the painting\'s Download has ' + k + ' ' + gs[k] + ', the song\'s ' + ds[k]);
  const end = c.bottom - R(a).bottom, side = c.right - R(a).right; if (Math.abs(end - side) > 2) bad.push('under the last row there is ' + Math.round(end) + 'px to the card\'s edge, ' + Math.round(side) + 'px beside it');
  { const t = w.closest('.rel-tracklist'); if (R(t).bottom < G.bottom - .5) bad.push('the list cuts the painting\'s buttons off'); t.scrollTop = 50; if (t.scrollTop) bad.push('the song list scrolls inside itself by ' + t.scrollTop + 'px'); }
  for (const k of ['boxShadow', 'borderTopWidth', 'borderRadius', 'backgroundColor', 'color', 'fontSize', 'fontWeight']) if (cs[k] !== ds[k]) bad.push('the painting\'s View has ' + k + ' ' + cs[k] + ', Download ' + ds[k]);
  /* (under 360px the tray's buttons lie side by side under its words, in two halves) */ if (innerWidth < 360 ? Math.abs(B.width - G.width) > 1 || Math.abs(B.height - 52) > 1 || B.top < R(a.querySelector('.song-art-size')).bottom : phone ? Math.abs(B.width - 52) > 1 || Math.abs(B.height - 52) > 1 : Math.abs(B.left - play.left) > 1 || Math.abs(play.left - R(a).left - 6) > 1 || Math.abs(B.width - play.width) > 1 || B.height < 40) bad.push('the painting\'s tray does not start under Play, its View as wide (' + [R(a).left, B.width, B.height].map(Math.round) + ')');
  { const A = R(a), as = getComputedStyle(a); if (/, 0\)$|transparent/.test(as.backgroundColor) || as.boxShadow === 'none') bad.push('the painting is not in a tray of its song\'s'); if (Math.abs((B.left - A.left) - (A.right - R(a.querySelector('.song-art-dl')).right)) > 1 || B.left - A.left < 4) bad.push('the painting\'s buttons are not set in from its tray evenly'); if (parseFloat(getComputedStyle(nm).fontSize) >= parseFloat(getComputedStyle(w.querySelector('.rel-track-title')).fontSize)) bad.push('the painting\'s name is as large as the song\'s'); }
  if (!phone && Math.abs(N.left - T.left) > 1.5) bad.push('the painting\'s name is not under the song\'s (' + Math.round(N.left) + ', ' + Math.round(T.left) + ')');
  const l = a.querySelector('.epk-by-link'), sz = [a.querySelector('.song-art-size'), a.querySelector('.epk-len')].filter(vis); if (!/^Painting\s*(\u2013 )?\s*by Mia Baker/.test(nm.innerText.trim()) || !/miabakerart/.test(l.href)) bad.push('the painting\'s line does not read "Painting - by Mia Baker", linked: ' + nm.innerText);
  if (sz.length !== 1 || !/1931 \u00d7 1931 px/.test(sz[0].textContent)) bad.push('the painting\'s size is shown ' + sz.length + ' times');
  else if (sz[0].className === 'song-art-size' && innerWidth > 440 && Math.abs(R(sz[0]).right - R(w.querySelector('.rel-track-len')).right) > 1.5) bad.push('the painting\'s size does not end where the song\'s length does');
  if (R(l).right > R(a).right + .5 || R(a).right > c.right + .5 || R(a).bottom > c.bottom + .5) bad.push('the painting\'s line runs out of its row');
  for (const o of w.querySelectorAll(phone ? '.rel-track, .rel-track-wrap > .rel-lyrics-toggle' : '.rel-track-word, .rel-track-wrap > .rel-lyrics-toggle')) { const O = R(o); if (O.width && R(a).top < O.bottom + 3) bad.push('the painting\'s line is not clear under ' + o.className); }
  return bad; })()"""
SONG_ART_OPEN = r"""(() => { const m = document.querySelector('dialog.mp[open]'); if (!m || !m.querySelector('.kp-art')) return ['View on the painting\'s line did not open the painting'];
  const i = m.querySelector('.kp-img'), t = (m.querySelector('.kp-meta') || {}).innerText || '', bad = [];
  if (!/somewhere-sometime-moon/.test(i.currentSrc || i.src) || !i.naturalWidth) bad.push('the viewer does not show the painting');
  if (!/Mia Baker, Untitled, 2022\. Oil pastel\./.test(t) || !m.querySelector('.kp-meta a[href*="miabakerart"]')) bad.push('the painting has no label naming and linking its painter: ' + t.slice(0, 60));
  const k = m.querySelector('.kp-dl'); if (!k || !k.getClientRects().length || !/somewhere-sometime-moon\.png$/.test(k.href)) bad.push('the viewer has no Download for the painting');
  return bad; })()"""
def one_look(br, url):
    """Every button at rest is the one outline (owner, 2026-12-28: "i said consistency is important"): no fill, a 1.5px slate edge
    (red on Close). Listen, the streaming tiles, the hero's Expand and the arrows over a video are the owner's exceptions."""
    fails = []
    for w, h in [(1440, 900), (390, 844)]:
        p = Page(br, url, w, h)
        try:
            p.go(); p.pg.mouse.move(2, h - 2)
            fails += [f'{w}px home: {e} is not the one outline' for e in p.js(ONE_LOOK)]
            fails += [f'{w}px home: {e}' for e in p.js(ONE_SHAPE)]
            for sec in ('music', 'videos', 'epk', 'contact'):   # (each while it is the open one: opening the next may shut it)
                p.js(f"openSection('{sec}')"); p.pg.wait_for_timeout(1800)
                fails += [f'{w}px {sec} open: {e} is not the one outline' for e in p.js(ONE_LOOK)]
                fails += [f'{w}px {sec} open: {e}' for e in p.js(ONE_SHAPE)]
                if sec == 'epk': fails += [f'{w}px press kit: {e}' for e in p.js(KIT_TILES)]
            p.js("openSection('music')"); p.pg.wait_for_timeout(1500); p.js("document.querySelector('#music .rel-tl-toggle').click()"); p.pg.wait_for_timeout(2200); p.pg.mouse.move(2, h - 2); p.pg.wait_for_timeout(600)
            fails += [f'{w}px album open: {e} is not the one outline' for e in p.js(ONE_LOOK)]
            fails += [f'{w}px album open: {e}' for e in p.js(ONE_SHAPE)]
            fails += [f'{w}px album open: {e}' for e in p.js(SONG_ART)]   # (the painting behind a button in its song's row: owner, 2026-12-30)
            if w in (390, 1440):
                p.js("document.querySelector('.song-art-view').click()"); p.pg.wait_for_timeout(2500)
                fails += [f'{w}px painting View pressed: {e}' for e in p.js(SONG_ART_OPEN)]
                p.pg.keyboard.press('Escape'); p.pg.wait_for_timeout(900)
                if p.js("!!document.querySelector('dialog.mp[open]')"): fails.append(f'{w}px: Escape did not close the painting')
            # (a song's lyric lines are whole: the song is sized so its longest line fits, down to 12px, and only past that do long lines wrap, near
            #  their middle - owner, 2026-12-30: "id rather the lines not wrap at all. i wish they just fit better")
            LT = "[...document.querySelectorAll('#music .rel-card.tracks-open .rel-track-wrap')].map(t => [...t.querySelectorAll('button.rel-lyrics-toggle')].find(b => b.getBoundingClientRect().width > 0)).filter(Boolean)"   # (one per song)
            seen = []
            for k in range(min(4, p.js(LT + '.length'))):
                p.js(f"{LT}[{k}].click()"); p.pg.wait_for_timeout(3000)   # (pressing the next song's Lyrics shuts the one before)
                lw = p.js(LYR_WRAP); seen.append(lw)
                fails += [f"{w}px lyrics, song {k + 1}: {e}" for e in ([lw['err']] if lw.get('err') else lw['bad'])]
            p.js("(() => { const b = [...document.querySelectorAll('#music .rel-card.tracks-open button.rel-lyrics-toggle.open')].find(b => !b.closest('.fold-ghost') && b.getBoundingClientRect().width > 0); b && b.click(); })()"); p.pg.wait_for_timeout(3200)
            if p.mob and not any(x.get('fs', 99) < 16.4 and not x.get('wrapMode') for x in seen): fails.append(f'{w}px lyrics: no song was sized down to fit, so the fit was not checked')
            # (the Close of each window: the full player, the viewer, a panel)
            for name, how in (('full player', "document.querySelector('#music .rel-track').click(); setTimeout(() => document.querySelector('.np-open').click(), 1200)"),
                              ('viewer', "openSection('videos'); setTimeout(() => document.querySelector('#videos .vid-card').click(), 1500)"),
                              ('search', "document.querySelector('.k-search-btn, .nav-toggle').click()")):
                p.js(how); p.pg.wait_for_timeout(3600); p.js("document.activeElement && document.activeElement.blur()"); p.pg.mouse.move(2, h - 2); p.pg.wait_for_timeout(700)
                got = p.js(ONE_SHAPE)
                if name != 'search' or not p.mob: fails += [f'{w}px {name}: {e}' for e in got] + ([f'{w}px {name}: no Close was shown'] if not p.js(SHAPE_SEEN.replace('Q', '#fs-end, .mp-close, .k-palette-close')) else [])
                p.pg.keyboard.press('Escape'); p.pg.wait_for_timeout(900)
            if p.mob:
                p.go(); p.pg.locator('.nav-toggle').click(); p.pg.wait_for_timeout(900)
                fails += [f'{w}px menu: {e} is not the one outline' for e in p.js(ONE_LOOK) if not e.startswith('Menu')]
            for path in ('privacy/', '404.html'):
                p.go(path, ready=False); p.pg.mouse.move(2, h - 2); p.pg.wait_for_timeout(600)
                fails += [f'{w}px /{path}: {e} is not the one outline' for e in p.js(ONE_LOOK)]
        except Exception as e: fails.append(f'one look {w}px: crashed: {str(e)[:160]}')
        finally: p.close()
    return fails


HELD_LIST = r"""(() => { window.__hb = [...document.querySelectorAll('button, a[class], [role=button]')].filter(b => { const r = b.getBoundingClientRect(); return r.width > 20 && r.height > 20 && getComputedStyle(b).visibility !== 'hidden' && !b.closest('[hidden], .fold-ghost, dialog:not([open])'); });
  __hb.forEach((b, i) => b.setAttribute('data-hb', i)); return __hb.map(b => (b.id ? '#' + b.id + ' ' : '') + String(b.className.baseVal || b.className || b.tagName).slice(0, 48) + ' "' + (b.innerText || b.getAttribute('aria-label') || '').trim().replace(/\s+/g, ' ').slice(0, 18) + '"'); })()"""
HELD_INK = r"""(i) => { const b = __hb[i]; if (!b || !b.isConnected) return null;
  const lum = c => { const m = c.match(/[\d.]+/g).map(Number); return [(0.2126 * m[0] + 0.7152 * m[1] + 0.0722 * m[2]) / 255, m.length > 3 ? m[3] : 1]; }, out = [];
  for (const e of [b, ...b.querySelectorAll('*')]) { if (e.tagName !== 'svg' && ![...e.childNodes].some(n => n.nodeType === 3 && n.textContent.trim())) continue;
    const cs = getComputedStyle(e); if (cs.visibility === 'hidden' || cs.display === 'none' || +cs.opacity < .1 || e.closest('.sr-only')) continue;
    const [l, a] = lum(cs.color); if (l >= .3 || a <= .3) continue;
    let lit = false; for (let q = e; q && q !== document.documentElement; q = q.parentElement) { const bc = getComputedStyle(q), [bl, ba] = lum(bc.backgroundColor); if (ba > .5) { lit = bl >= .35; break; } if (bc.backgroundImage !== 'none' && b.contains(q)) { lit = true; break; } }
    if (!lit) out.push(String(e.getAttribute('class') || e.tagName).slice(0, 24) + ' is ' + cs.color); }
  return out.length ? out.slice(0, 2).join(', ') : null; }"""
def held_ink(br, url):
    """(owner, 2026-12-30: "when i click a button on mobile, the highlight holds and turns the text black. since there is no button fill and the
    background is dark, never make the text black") On a phone a tapped button stays "hovered" until the next tap. Every button, held and
    pressed, in every part of the page: no word or picture goes dark unless a light fill is behind it."""
    fails = []; seen = set()
    music = ["openSection('music')", "document.querySelector('#music .rel-tl-toggle').click()"]
    states = [('home', []), ('music', music[:1]), ('album', music), ('lyrics', music + ["document.querySelector('#music .rel-card.tracks-open button.rel-lyrics-toggle:not(.rel-song-dl)').click()"]),
              ('playing', music + ["document.querySelector('#music .rel-card.tracks-open button.rel-track').click()"]),
              ('videos', ["openSection('videos')"]), ('press kit', ["openSection('epk')", "document.querySelector('#epk .epk-show').click()"]),
              ('contact', ["openSection('contact')"]), ('menu', ["document.querySelector('.nav-toggle').click()"])]
    for name, pre in states:
        p = Page(br, url, 390, 844)
        try:
            p.go(wait=2500)
            for q in pre: p.js(q); p.pg.wait_for_timeout(2200)
            names = p.js(HELD_LIST); cdp = p.ctx.new_cdp_session(p.pg); cdp.send('DOM.enable'); cdp.send('CSS.enable'); root = cdp.send('DOM.getDocument')['root']['nodeId']
            if len(names) < 8: fails.append(f'held {name}: only {len(names)} buttons found')
            for i, nm in enumerate(names):
                key = re.sub(r'\d+', '', nm.split(' "')[0])
                if key in seen: continue
                seen.add(key)
                if p.js(HELD_INK, i): continue   # (dark on a light fill at rest is the at-rest checks' business)
                nid = cdp.send('DOM.querySelector', {'nodeId': root, 'selector': f'[data-hb="{i}"]'})['nodeId']
                if not nid: continue
                for st in (['hover'], ['hover', 'active'], ['active']):
                    cdp.send('CSS.forcePseudoState', {'nodeId': nid, 'forcedPseudoClasses': st}); p.pg.wait_for_timeout(420)
                    bad = p.js(HELD_INK, i)
                    if bad: fails.append(f'held {name}: {nm} {"+".join(st)} on a phone: {bad} with no light fill behind it'); break
                cdp.send('CSS.forcePseudoState', {'nodeId': nid, 'forcedPseudoClasses': []})
        except Exception as e: fails.append(f'held {name}: crashed: {str(e)[:160]}')
        finally: p.close()
    return fails

PHONE_BAR = r"""(() => { const b = document.getElementById('player-bar'), B = b.getBoundingClientRect(), bad = [], R = e => e.getBoundingClientRect();
  if (B.height > 100) bad.push('the bar is ' + Math.round(B.height) + 'px tall');
  for (const id of ['np-shuffle', 'np-prev', 'np-next', 'np-repeat']) if (R(document.getElementById(id)).width) bad.push(id + ' is on the bar');
  const row = ['np-expand', 'np-play', 'np-close'].map(id => document.getElementById(id));
  for (const e of row) { const r = R(e); if (r.width < 44 || r.height < 44) bad.push(e.id + ' is ' + Math.round(r.width) + 'x' + Math.round(r.height)); if (Math.abs(r.top - R(row[0]).top) > 1) bad.push(e.id + ' is not on the row of the song'); if (r.left < B.left || r.right > B.right + .5) bad.push(e.id + ' runs out of the bar'); if ((e.id !== 'np-close' && !e.querySelector('svg, .pt, img')) || !((e.innerText || '') + (e.getAttribute('aria-label') || '')).trim()) bad.push(e.id + ' lacks a picture or a name'); }
  for (let i = 1; i < row.length; i++) if (R(row[i]).left < R(row[i - 1]).right - .5) bad.push(row[i].id + ' lies over ' + row[i - 1].id);
  const t = R(document.getElementById('np-bar-progress')); if (!t.width || t.top < R(row[0]).bottom - 1 || t.bottom > B.bottom) bad.push('the time line is not under the row, inside the bar');
  const n = R(document.getElementById('np-track')); if (n.width < 20) bad.push('the song name has ' + Math.round(n.width) + 'px');
  return bad; })()"""
def phone_bar(br, url):
    """(owner, 2026-12-30: the phone player bar was 149px, a sixth of the screen - "i meant 2 and 5") On a phone the bar is one row - the song
    with its Expand, Play and Close - and the time line: 100px or less, each button 44px with its picture and word, nothing overlapping."""
    fails = []
    for w, h in [(320, 568), (390, 844), (600, 900)]:
        p = Page(br, url, w, h, mob=True)
        try:
            p.go(wait=2500); p.js("openSection('music')"); p.pg.wait_for_timeout(1500); p.js("document.querySelector('#music .rel-tl-toggle').click()"); p.pg.wait_for_timeout(2400)
            p.js("document.querySelector('#music .rel-card.tracks-open button.rel-track').click()"); p.pg.wait_for_timeout(2500)
            fails += [f'{w}px player bar: {e}' for e in p.js(PHONE_BAR)]
            p.js("document.getElementById('np-play').click()"); p.pg.wait_for_timeout(700)
            if not p.js("document.querySelector('audio') ? document.querySelector('audio').paused : (window._audio || {}).paused !== false"): fails.append(f'{w}px player bar: its Play did not pause the song')
            fails += [f'{w}px player bar paused: {e}' for e in p.js(PHONE_BAR)]
            fails += [f'{w}px player bar: {e}' for e in p.errs]
        except Exception as e: fails.append(f'{w}px player bar: crashed: {str(e)[:160]}')
        finally: p.close()
    return fails

# (owner, 2026-12-31, the Contact card: the hairline under an open section's header sat 11px below the card's top, measured mid-glide)
TRAY = """() => [...document.querySelectorAll('section.sec-open.has-tray')].map(s => { const b = s.querySelector('.sec-btns'); let y = b.nextElementSibling; while (y && !y.getClientRects().length) y = y.nextElementSibling; if (!y) return '';
  const want = (b.getBoundingClientRect().bottom + y.getBoundingClientRect().top) / 2 - s.getBoundingClientRect().top, got = parseFloat(s.style.getPropertyValue('--head-h')); return Math.abs(got - want) > 1.5 ? s.id + ': the line under its header is at ' + got + 'px, not ' + Math.round(want) : '' }).filter(Boolean)"""

def tray_line(br, url):
    fails = []; p = Page(br, url, 1920, 925, mob=False)
    try:
        p.go()
        for seq in (['music', 'contact', 'contact'], ['contact', 'contact'], ['contact', 'videos'], ['videos', 'contact'], ['contact', 'music'], ['music', 'videos', 'contact'], ['contact', 'contact', 'contact'], ['videos', 'music']):
            for i in seq:
                for k in range(40):   # (pressed where it is now, once it is on the screen: the page may still be moving, and carry it off again)
                    if k % 10 == 0: p.pg.query_selector(f'#{i} .sec-toggle').scroll_into_view_if_needed(timeout=2000)
                    xy = p.js("s => { const r = document.querySelector(s).getBoundingClientRect(), x = r.x + r.width / 2, y = r.y + r.height / 2; return y > 70 && y < innerHeight - 5 ? [x, y] : null }", f'#{i} .sec-toggle')
                    if xy: p.pg.mouse.click(*xy); break
                    p.pg.wait_for_timeout(50)
                else: fails.append(f'{i}: its button never came on the screen')
                p.pg.wait_for_timeout(60)
            p.pg.wait_for_timeout(1400); fails += [f'1920x925 sections pressed quickly ({", ".join(seq)}): {e}' for e in p.js(TRAY)]
    except Exception as e: fails.append(f'sections pressed quickly: crashed: {str(e)[:160]}')
    finally: p.close()
    return fails

def check_layout(br, url):
    fails = one_look(br, url) + held_ink(br, url) + phone_bar(br, url)
    for w, h in PHONES + DESKS + [(1700, 400), (1700, 300), (800, 340), (568, 320)]:
        p = Page(br, url, w, h)
        try:
            p.go(); fails += [f'{w}x{h} top: {e}' for e in p.js(LAYOUT)]
            p.js("openSection('music')"); p.pg.wait_for_timeout(900); p.js("document.getElementById('music').scrollIntoView()"); p.pg.wait_for_timeout(1200)
            fails += [f'{w}x{h} music: {e}' for e in p.js(LAYOUT) if 'Listen' not in e and 'name' not in e]
            fails += [f'{w}x{h}: {e}' for e in p.errs]
        except Exception as e: fails.append(f'{w}x{h}: crashed: {str(e)[:160]}')
        finally: p.close()
    # every state at the narrowest and widest
    for w, h in [(320, 568), (2560, 1440)]:
        p = Page(br, url, w, h)
        try:
            p.go()
            steps = [("contact", "openSection('contact')"), ("press kit", "openSection('epk')"), ("press kit expanded", None), ("music", "openSection('music')"),
                     ("album", None), ("lyrics", None), ("videos", "openSection('videos')"), ("settings", None)]
            for name, js in steps:
                if js: p.js(js); p.pg.wait_for_timeout(1000)
                elif name == 'press kit expanded': p.press('#epk .epk-show', 1800)
                elif name == 'album': p.press('#music .rel-card:nth-of-type(2) .rel-tl-toggle', 1800)
                elif name == 'lyrics': p.press('#music .rel-card.tracks-open button.rel-lyrics-toggle', 1500)
                elif name == 'settings':
                    if not p.press('.k-settings-btn', 900): p.press('.nav-toggle', 900)
                fails += [f'{w}x{h} {name}: {e}' for e in p.js(STATE) if 'sideways' in e]
                sp = p.js("""() => { const out = []; for (const e of document.querySelectorAll('main *, footer *, dialog[open] *, .k-palette *, .nav-drawer *')) { const r = e.getBoundingClientRect();
                    if (!r.width || r.right <= innerWidth + 2 || getComputedStyle(e).position === 'fixed' || e.closest('.marquee, [class*=marq], .rel-track-title, .sr-only, svg, [aria-hidden=true]')) continue;
                    let c = false; for (let x = e.parentElement; x && x !== document.body; x = x.parentElement) { const o = getComputedStyle(x); if (/hidden|clip|auto|scroll/.test(o.overflowX)) { c = x.getBoundingClientRect().right <= innerWidth + 2; break; } }
                    if (!c) { out.push((e.className.baseVal ?? e.className).toString().slice(0, 40) + ' right ' + Math.round(r.right)); if (out.length > 2) break; } } return out; }""")
                fails += [f'{w}x{h} {name}: spills off screen: {x}' for x in sp]
            fails += [f'{w}x{h} states: {e}' for e in p.errs]
        except Exception as e: fails.append(f'{w}x{h} states: crashed: {str(e)[:160]}')
        finally: p.close()
    # a window opened wide and then narrowed, and the other way
    p = Page(br, url, 1920, 1080, mob=False)
    try:
        p.go(); p.js("openSection('music')"); p.pg.wait_for_timeout(800)
        for w, h in [(1280, 800), (900, 700), (600, 800), (360, 740), (1440, 900), (2560, 1440), (1700, 400)]:
            p.pg.set_viewport_size({'width': w, 'height': h}); p.pg.wait_for_timeout(900)
            fails += [f'resized to {w}x{h}: {e}' for e in p.js(LAYOUT) if 'Listen' not in e and 'name' not in e and 'under 44px' not in e]
        fails += [f'resize: {e}' for e in p.errs]
    finally: p.close()
    # a storm of 60 random sizes, some a frame apart, while an album glides open: it settles whole at each end size
    import random; rnd = random.Random(7)
    p = Page(br, url, 1440, 900, mob=False)
    try:
        p.go(); p.js("openSection('music')"); p.pg.wait_for_timeout(900); p.press('#music .rel-card:nth-of-type(2) .rel-tl-toggle', 200)
        for i in range(60): p.pg.set_viewport_size({'width': rnd.randint(320, 2560), 'height': rnd.randint(300, 1440)}); p.pg.wait_for_timeout(rnd.choice([0, 8, 16, 40]))
        for w, h in [(390, 844), (1920, 1080)]:
            p.pg.set_viewport_size({'width': w, 'height': h}); p.pg.wait_for_timeout(3000)
            fails += [f'resize storm, then {w}x{h}: {e}' for e in p.js(STATE) + [x for x in p.js(LAYOUT) if 'Listen' not in x and 'name' not in x and '44px' not in x]]
        p.press('#music .rel-card.tracks-open .rel-tl-toggle', 2500)
        fails += [f'resize storm, then closed: {e}' for e in p.js(STATE) + p.errs]
    except Exception as e: fails.append(f'resize storm: crashed: {str(e)[:160]}')
    finally: p.close()
    return fails + tray_line(br, url)


def check_hammer(br, url):
    fails = []
    for w, h, rm in [(390, 844, False), (1920, 1080, False), (390, 844, True)]:
        p = Page(br, url, w, h)
        if rm: p.ctx.close(); p.ctx = br.new_context(viewport={'width': w, 'height': h}, device_scale_factor=2, is_mobile=True, has_touch=True, reduced_motion='reduce'); p.pg = p.ctx.new_page(); p.pg.on('pageerror', lambda e: p.errs.append('pageerror: ' + str(e)[:200])); p.pg.on('console', lambda m: p.errs.append('console: ' + m.text[:200]) if m.type == 'error' and not IGNORE.search(m.text) else None)
        try:
            p.go()
            def hammer(sel, n, gap):
                if not p.scroll_to(sel): return
                p.pg.wait_for_timeout(150)
                for i in range(n):
                    xy = p.js("(s)=>{const b=document.querySelector(s);if(!b)return null;const q=b.getBoundingClientRect();return q.width?[q.x+q.width/2,q.y+q.height/2]:null}", sel)
                    if not xy: break
                    (p.pg.touchscreen.tap if p.mob else p.pg.mouse.click)(*xy); p.pg.wait_for_timeout(gap)
                p.pg.wait_for_timeout(2500)
            p.js("openSection('music')"); p.pg.wait_for_timeout(1500); p.js("document.getElementById('releases-grid').scrollIntoView({behavior:'instant'})"); p.pg.wait_for_timeout(1200); base = p.js(PARTS)
            for gap in (30, 120, 400):
                hammer('#contact .sec-toggle', 7, gap)
                p.js("openSection('music')"); p.pg.wait_for_timeout(900)
                hammer('#music .rel-card:nth-of-type(2) .rel-tl-toggle', 7, gap)
                hammer('#music .rel-card:nth-of-type(1) .rel-tl-toggle', 3, gap)
                hammer('#music .rel-card:nth-of-type(3) .rel-tl-toggle', 5, gap)
                if p.js("!!document.querySelector('#music .rel-card.tracks-open button.rel-lyrics-toggle')"):
                    hammer('#music .rel-card.tracks-open button.rel-lyrics-toggle', 5, gap)
                hammer('.nav-listen-btn', 5, gap); p.pg.keyboard.press('Escape')
                hammer('#featured-open', 3, gap)
                st = p.js(STATE)
                if st:   # (settled late, or stuck for good: both are faults, told apart)
                    p.pg.wait_for_timeout(4000); st2 = p.js(STATE)
                    st = [e + (' (stuck)' if e in st2 else ' (took over 2.5s to settle)') for e in st]
                fails += [f'{w}x{h}{" reduced motion" if rm else ""} gap {gap}ms: {e}' for e in st]
            # the toolbar's pop-ups opened and shut fast: each ends shut after Escape, its button agreeing
            for sel in ['.k-settings-btn', '.k-search-btn', '.nav-toggle', '.nav-listen-btn']:
                for i in range(6):
                    xy = p.js("(s)=>{const b=[...document.querySelectorAll(s)].find(e=>e.getBoundingClientRect().width>0);if(!b)return null;const q=b.getBoundingClientRect();return [q.x+q.width/2,q.y+q.height/2]}", sel)
                    if not xy: break
                    (p.pg.touchscreen.tap if p.mob else p.pg.mouse.click)(*xy); p.pg.wait_for_timeout(40)
                p.pg.wait_for_timeout(1200); p.pg.keyboard.press('Escape'); p.pg.wait_for_timeout(400); p.pg.keyboard.press('Escape'); p.pg.wait_for_timeout(800)
                left = p.js("[...document.querySelectorAll('dialog[open]')].map(d=>d.className.slice(0,30)).concat(document.querySelector('.nav.listen-open')?['listen']:[]).concat(document.querySelector('.nav-toggle')&&document.querySelector('.nav-toggle').getAttribute('aria-expanded')==='true'?['menu']:[])")
                fails += [f'{w}x{h}{" reduced motion" if rm else ""}: {sel} pressed 6x fast then Escape: still open: {x}' for x in left] + [f'{w}x{h} {sel} fast: {e}' for e in p.js(STATE)]
            # back to every album shut: each album's parts as a fresh page has them
            for i in range(3):
                if p.js("!!document.querySelector('#music .rel-card.tracks-open')"): p.press('#music .rel-card.tracks-open .rel-tl-toggle', 2200)
            p.js("document.getElementById('releases-grid').scrollIntoView({behavior:'instant'})"); p.pg.wait_for_timeout(1200); now = p.js(PARTS)
            for _ in range(15):   # (not as it started means it never returns: a glide still running on a busy machine is given up to 7.5s more to end)
                if now == base: break
                p.pg.wait_for_timeout(500); now = p.js(PARTS)
            for i, (a1, b1) in enumerate(zip(base, now)):
                if a1 != b1:
                    d = [f'{x} -> {y}' for x, y in zip(a1.split(';'), b1.split(';')) if x != y][:3]
                    fails.append(f'{w}x{h}: album {i + 1} not as it started after the presses: {d}')
            # a resize in the middle of a glide
            p.press('#music .rel-card:nth-of-type(2) .rel-tl-toggle', 120)
            p.pg.set_viewport_size({'width': 900 if w > 900 else 600, 'height': h}); p.pg.wait_for_timeout(2500)
            p.pg.set_viewport_size({'width': w, 'height': h}); p.pg.wait_for_timeout(2500)
            for _ in range(15):   # (left behind means never cleared: a glide still running on a busy machine is given up to 7.5s more to end)
                if not p.js(STATE): break
                p.pg.wait_for_timeout(500)
            fails += [f'{w}x{h} resize mid-glide: {e}' for e in p.js(STATE)]
            fails += [f'{w}x{h}: {e}' for e in p.errs]
        except Exception as e: fails.append(f'{w}x{h}: crashed: {str(e)[:160]}')
        finally: p.close()
    return fails


def check_network(br, url):
    fails = []
    cases = [('data file', r'/data\.[0-9a-f]+\.json'), ('data and content files', r'/data\.[0-9a-f]+\.json|/(releases|videos|lyrics)\.json'),
             ('stylesheet', r'/styles\.[0-9a-f]+\.min\.css'), ('main script', r'/main\.[0-9a-f]+\.js'), ('menus script', r'/kinetic\.[0-9a-f]+\.js'),
             ('stars script', r'/psyche\.[0-9a-f]+\.js'), ('early fit', r'/fit\.[0-9a-f]+\.js'), ('kit', r'/kit\.[0-9a-f]+\.js'),
             ('fonts', r'\.woff2'), ('images', r'\.(webp|png|jpg|svg)(\?|$)'), ('audio', r'\.(m4a|mp3)(\?|$)')]
    for name, pat in cases:
        p = Page(br, url, 390, 844, block=pat)
        try:
            p.go(ready=False, wait=6000)
            r = p.js("""() => ({cards: document.querySelectorAll('#releases-grid .rel-card').length, vids: document.querySelectorAll('#video-grid > *').length,
                         ready: !!window.openSection, js: document.documentElement.classList.contains('js'), open: document.querySelectorAll('section.sec-open').length,
                         sw: document.documentElement.scrollWidth, name: !!document.querySelector('.hero-name')})""")
            if r['cards'] < 1: fails.append(f'{name} failing: the albums are gone')
            if r['vids'] < 1: fails.append(f'{name} failing: the videos are gone')
            if r['sw'] > 391: fails.append(f'{name} failing: sideways scroll {r["sw"]}')
            if not r['ready'] and r['js'] and name not in ('stylesheet',): fails.append(f'{name} failing: page not usable (no script, sections still folded)')
            if r['ready']:
                p.press('#featured-open', 1800)
                if not p.js("document.querySelector('#music').classList.contains('sec-open')"): fails.append(f'{name} failing: Expand does nothing')
                if name == 'audio':
                    p.press('#music .rel-card.tracks-open .rel-track', 2500)
                    if p.js("!!document.querySelector('.rel-track.is-loading, .np-loading, [aria-busy=true]')"): fails.append('audio failing: player left loading')
            fails += [f'{name} failing: {e}' for e in p.errs if 'pageerror' in e]
        except Exception as e: fails.append(f'{name} failing: crashed: {str(e)[:160]}')
        finally: p.close()
    # the connection lost after the page loaded: a song, a video and the press kit each say so, nothing left busy
    for w in (390, 1440):
        p = Page(br, url, w, 900)
        try:
            p.go(); p.ctx.set_offline(True); p.errs.clear()
            p.js("openSection('music')"); p.pg.wait_for_timeout(900)
            p.press('#music .rel-card:nth-of-type(2) .rel-tl-toggle', 1800); p.press('#music .rel-card.tracks-open .rel-track', 4000)
            st = p.js("(()=>{const b=document.getElementById('np-play');return {lab:(b.getAttribute('aria-label')||'')+' '+(document.querySelector('.np-status, #np-msg, .np-err')||{textContent:''}).textContent,row:!!document.querySelector('.rel-track.active:not(.is-paused)'),busy:!!document.querySelector('.rel-track.is-loading,.np-loading')}})()")
            if st['row'] or st['busy'] or not re.search(r"couldn|could not|connection", st['lab'], re.I): fails.append(f'offline {w}: a song pressed offline does not say it failed ({st})')
            p.js("openSection('videos')"); p.pg.wait_for_timeout(900); p.press('#videos .vid-card-wrap .vid-play, #videos .vid-yt.vid-play', 6000)
            if not p.js("(()=>{const e=document.getElementById('lb-error');return !!e&&!e.hidden&&e.getBoundingClientRect().height>0})()"): fails.append(f'offline {w}: a video opened offline shows no error')
            p.pg.keyboard.press('Escape'); p.pg.wait_for_timeout(800)
            fails += [f'offline {w}: {e}' for e in p.errs if 'pageerror' in e] + [f'offline {w}: {e}' for e in p.js(STATE)]
        except Exception as e: fails.append(f'offline {w}: crashed: {str(e)[:160]}')
        finally: p.close()
    # slow phone: a press made before the scripts are ready is made once they are
    for sel, test in [('#featured-open', "document.querySelector('#music').classList.contains('sec-open')"),
                      ('.nav-toggle', "document.querySelector('.nav-toggle').getAttribute('aria-expanded')==='true'"),
                      ('.nav-listen-btn', "!!document.querySelector('.nav.listen-open')")]:
        p = Page(br, url, 390, 844, slow=True)
        try:
            p.pg.goto(url, wait_until='commit'); p.pg.wait_for_timeout(2300)
            xy = p.js("(s)=>{const b=document.querySelector(s);if(!b)return null;const q=b.getBoundingClientRect();return q.width?[q.x+q.width/2,q.y+q.height/2]:null}", sel)
            if xy: p.pg.touchscreen.tap(*xy)
            p.pg.wait_for_function('!!window.openSection', timeout=30000); p.pg.wait_for_timeout(2500)
            if not xy: fails.append(f'slow phone: {sel} not on screen at 2.3s')
            elif not p.js(test): fails.append(f'slow phone: early press on {sel} lost')
            fails += [f'slow phone: {e}' for e in p.errs]
        finally: p.close()
    # every picture a visit fetches is drawn by something on show: a sharp phone fetched a second cover for the shut player bar
    for w, h, dpr in ((390, 844, 3), (1440, 900, 1)):
        ctx = br.new_context(viewport={'width': w, 'height': h}, device_scale_factor=dpr, is_mobile=w < 768, has_touch=w < 768)
        try:
            pg = ctx.new_page(); pg.goto(url, wait_until='load', timeout=60000); pg.wait_for_timeout(5000)
            idle = pg.evaluate("""() => { const off = i => i.closest('[hidden]') || !i.checkVisibility() || (i.closest('#player-bar') && !document.getElementById('player-bar').classList.contains('show'));
                const imgs = [...document.images]; return performance.getEntriesByType('resource').filter(e => e.initiatorType === 'img')
                .map(e => e.name).filter(u => { const by = imgs.filter(i => i.currentSrc === u); return by.length && by.every(off); }).map(u => u.slice(-60)); }""")
            fails += [f'{w}px at {dpr}x: fetched for a hidden picture only: {u}' for u in idle]
        except Exception as e: fails.append(f'hidden pictures {w}: crashed: {str(e)[:160]}')
        finally: ctx.close()
    return fails


def _shows_fn():
    """build-fast.py's own _shows(), run on its own: the Shows section is dormant on the live page, so the check builds one."""
    import ast, types
    src = open(os.path.join(ROOT, 'build-fast.py'), encoding='utf-8').read()
    fn = next(n for n in ast.parse(src).body if isinstance(n, ast.FunctionDef) and n.name == '_shows')
    ns = {'json': json, 'sys': sys, 're': re}; exec(compile(ast.Module([fn], []), 'build-fast.py', 'exec'), ns)
    return ns['_shows']


def shows_check(br, url):
    """Shows (owner, 2026-12-23: "make it dormant for now"): a mistyped show stops the build with its reason; a list of shows
    renders every coming one escaped, dated and named, with no error, nothing wider than a phone, and the menu's Shows links;
    a show whose day has passed is gone; no shows leaves no section, button or link behind."""
    import datetime, tempfile
    fails, fn = [], _shows_fn()
    tpl = '<ul><!--SHOWS-NAV--></ul><nav><!--SHOWS-LINK--></nav><!--SHOWS-SECTION-->'
    d = lambda n: str(datetime.date.today() + datetime.timedelta(days=n))
    def run(rows):
        here = os.getcwd(); tmp = tempfile.mkdtemp()
        try:
            os.chdir(tmp)
            if rows is not None: open('shows.json', 'w').write(rows if isinstance(rows, str) else json.dumps(rows))
            return fn(tpl)
        finally: os.chdir(here)
    for why, rows in [('not a list', {'date': d(3)}), ('not JSON', '[{'), ('a date that is no date', [{'date': '2027-02-30', 'city': 'a', 'venue': 'b'}]),
                      ('no venue', [{'date': d(3), 'city': 'a'}]), ('a blank city', [{'date': d(3), 'city': '  ', 'venue': 'b'}]),
                      ('tickets not https', [{'date': d(3), 'city': 'a', 'venue': 'b', 'tickets': 'javascript:alert(1)'}]),
                      ('an unknown field', [{'date': d(3), 'city': 'a', 'venue': 'b', 'price': 5}]), ('a show that is not an object', ['x'])]:
        try: run(rows); fails.append(f'shows.json with {why} built anyway')
        except SystemExit: pass
        except Exception as e: fails.append(f'shows.json with {why}: crashed instead of saying why ({type(e).__name__})')
    for why, rows in [('missing', None), ('empty', []), ('only past shows', [{'date': d(-1), 'city': 'a', 'venue': 'b'}])]:
        out = run(rows)
        if out != '<ul></ul><nav></nav>': fails.append(f'shows.json {why}: left {out[:80]!r}')
    evil = '<img src=x onerror="window.__pwned=1">'
    rows = [{'date': d(40), 'city': 'Tulsa, OK', 'venue': 'The Vanguard', 'time': '8 pm', 'tickets': 'https://example.com/t?a=1&b=2', 'note': 'all ages'},
            {'date': d(2), 'city': evil, 'venue': 'Caf\u00e9 "Quotes" & Co', 'note': 'x' * 300}, {'date': d(-3), 'city': 'Gone', 'venue': 'Past'}]
    try: out = run(rows)
    except SystemExit as e: return fails + [f'a good shows.json stopped the build: {e}']
    sec = re.search(r'<section.*</section>', out, re.S)
    if not sec: return fails + ['a good shows.json made no Shows section']
    for ld in re.findall(r'<script type="application/ld\+json">(.*?)</script>', out, re.S):
        try: ev = json.loads(ld)
        except ValueError as e: fails.append(f'the shows schema does not parse: {e}'); continue
        if [x['startDate'] for x in ev] != [d(2), d(40)]: fails.append(f'the shows schema lists {[x["startDate"] for x in ev]}, not the coming shows in order')
    yday = f'<li class="show-row" data-date="{d(-1)}"><span class="show-city">Yesterday</span></li>'   # (a show that passed after the build)
    navli, link = re.match(r'<ul>(.*?)</ul><nav>(.*?)</nav>', out, re.S).groups()
    home = open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read()
    def page_with(section):
        h = re.sub(r'(<li><a href="#videos".*?</li>)', lambda m: m.group(1) + navli, home, count=1, flags=re.S)
        h = h.replace('<a href="#videos">Videos</a>', '<a href="#videos">Videos</a>' + link, 1)
        return h.replace('</main>', section + '</main>', 1)
    full = page_with(sec.group(0).replace('role="list">', 'role="list">' + yday, 1))
    none_left = page_with(re.sub(r'<li class="show-row".*?</li>', '', sec.group(0), flags=re.S).replace('role="list">', 'role="list">' + yday, 1))
    for w, h in [(320, 700), (1440, 900)]:
        for which, body in (('coming', full), ('passed', none_left)):
            p = Page(br, url, w, h)
            try:
                p.pg.route(url, lambda r, _q, b=body: r.fulfill(status=200, content_type='text/html; charset=utf-8', body=b))
                p.go()
                if which == 'passed':
                    if p.js("!!document.getElementById('shows') || !!document.querySelector('a[href=\"#shows\"]')"): fails.append(f'shows {w}: a page built before its last show passed still shows the section or a Shows link')
                else:
                    links = p.js("document.querySelectorAll('a[href=\"#shows\"]').length")
                    if links < 2: fails.append(f'shows {w}: {links} Shows links (toolbar and menu)')
                    p.press('#shows .sec-toggle', 1400)
                    r = p.js("""() => { const s = document.getElementById('shows'), rows = [...s.querySelectorAll('.show-row')], bad = [];
                      if (s.querySelector('.sec-toggle').getAttribute('aria-expanded') !== 'true') bad.push('Expand did not open Shows');
                      if (window.__pwned) bad.push('a show name ran as markup');
                      if (rows.length !== 2) bad.push(rows.length + ' rows, not the 2 coming shows');
                      const sw = document.documentElement.scrollWidth; if (sw > innerWidth) bad.push('the page is ' + sw + 'px wide');
                      rows.forEach(r => { const b = r.getBoundingClientRect(); if (b.right > innerWidth + .5 || b.left < -.5 || !b.height) bad.push('a row is off the screen or empty'); });
                      const tix = s.querySelector('.show-tix'), b = tix.getBoundingClientRect();
                      if (!tix.getAttribute('aria-label') || !tix.querySelector('svg') || !tix.textContent.trim()) bad.push('Tickets lacks a picture, word or name');
                      if (innerWidth < 768 && (b.width < 44 || b.height < 44)) bad.push('Tickets is ' + Math.round(b.width) + 'x' + Math.round(b.height) + 'px');
                      if (tix.getAttribute('href') !== 'https://example.com/t?a=1&b=2') bad.push('Tickets goes to ' + tix.getAttribute('href'));
                      if ((s.querySelector('.show-city') || {}).textContent.indexOf('<img') < 0) bad.push('a show name was not shown as written');
                      return bad; }""")
                    fails += [f'shows {w}: {b}' for b in r]
                fails += [f'shows {w} {which}: {e}' for e in p.errs]
            except Exception as e: fails.append(f'shows {w} {which}: {str(e)[:200]}')
            finally: p.close()
    return fails


def check_inputs(br, url):
    fails = []
    hostile = ['', ' ', 'a' * 5000, '(.*[', '\\', '<img src=x onerror="window.__pwned=1">', '"><script>window.__pwned=1</script>', '${7*7}{{7*7}}',
               '😀🎸🔥', '\u202eevil', 'null', 'undefined', '%00%2e%2e%2f', "'; DROP TABLE x; --", 'Ash Stu ' * 300, 'pretend']
    for w, h in [(390, 844), (1440, 900)]:
        p = Page(br, url, w, h)
        try:
            p.go()
            if not p.mob or p.js("!!document.querySelector('.k-search-btn') && document.querySelector('.k-search-btn').getBoundingClientRect().width>0"):
                p.press('.k-search-btn', 600)
            for s in hostile:
                ok = p.js("(v)=>{const i=[...document.querySelectorAll('.k-si-input, input[type=search]')].find(e=>e.getBoundingClientRect().width>0)||document.querySelector('.k-si-input');if(!i)return false;i.focus();i.value=v;i.dispatchEvent(new Event('input',{bubbles:true}));return true}", s)
                if not ok: fails.append(f'{w}: no search field'); break
                p.pg.wait_for_timeout(250)
                p.pg.keyboard.press('Enter'); p.pg.wait_for_timeout(250)
                if p.js('!!window.__pwned'): fails.append(f'{w}: search input ran as code: {s[:30]}'); break
            p.pg.keyboard.press('Escape'); p.pg.wait_for_timeout(500)
            # contact form: empty and hostile, never really sent
            p.js("openSection('contact')"); p.pg.wait_for_timeout(1000)
            form = p.js("!!document.querySelector('#contact form')")
            if form:
                p.js("(()=>{const f=document.querySelector('#contact form');f.scrollIntoView({block:'center'})})()"); p.pg.wait_for_timeout(300)
                sub = "#contact form [type=submit], #contact form button:not([type=button])"
                p.press(sub, 800)
                if p.js("!!window.__pwned"): fails.append(f'{w}: form ran code')
                for v in hostile[2:8]:
                    p.js("(v)=>{for(const i of document.querySelectorAll('#contact form input:not([type=hidden]):not(.cf-trap), #contact form textarea')){i.value=v;i.dispatchEvent(new Event('input',{bubbles:true}))}}", v)
                    p.press(sub, 600)
                    if p.js("!!window.__pwned"): fails.append(f'{w}: form input ran as code: {v[:30]}'); break
            fails += [f'{w}: {e}' for e in p.errs]
            fails += [f'{w}: {e}' for e in p.js(STATE) if 'sideways' in e]
        except Exception as e: fails.append(f'{w}: crashed: {str(e)[:160]}')
        finally: p.close()
    return fails + shows_check(br, url)


def check_keys(br, url):
    fails = []
    for w, h in [(390, 844), (1440, 900)]:
        p = Page(br, url, w, h, mob=False)
        try:
            p.go()
            seen = []
            for i in range(160):
                p.pg.keyboard.press('Tab')
                d = p.js("(()=>{const a=document.activeElement;if(!a||a===document.body)return null;const r=a.getBoundingClientRect();const cs=getComputedStyle(a);return [a.tagName,(a.className.baseVal??a.className).toString().slice(0,30),a.id,Math.round(r.width),Math.round(r.height),cs.visibility,(a.getAttribute('aria-label')||a.textContent||'').trim().slice(0,30),cs.outlineStyle!=='none'||cs.boxShadow!=='none']})()")
                if d: seen.append(d)
            names = ' '.join(x[1] + ' ' + x[2] for x in seen)
            for need in ['sec-toggle', 'nav-listen-btn' if w < 768 else 'nav-listen-btn']:
                if need not in names: fails.append(f'{w}: Tab never reaches {need}')
            hidden = [x for x in seen if (x[3] < 2 or x[4] < 2 or x[5] == 'hidden') and 'skip' not in x[1] and 'sr-only' not in x[1]]
            if hidden: fails.append(f'{w}: Tab stops on something unseen: {hidden[:3]}')
            # Enter opens a section, Escape closes an open dialog and focus comes back to its opener
            p.js("(()=>{const b=document.querySelector('#contact .sec-toggle');b.focus()})()"); p.pg.keyboard.press('Enter'); p.pg.wait_for_timeout(1200)
            if not p.js("document.getElementById('contact').classList.contains('sec-open')"): fails.append(f'{w}: Enter on Contact did not open it')
            p.pg.keyboard.press('Enter'); p.pg.wait_for_timeout(1200)
            for opener in ['.k-settings-btn', '.k-search-btn', '.nav-toggle', '.nav-listen-btn']:
                ok = p.js("(s)=>{const b=[...document.querySelectorAll(s)].find(e=>e.getBoundingClientRect().width>0);if(!b)return false;b.focus();return document.activeElement===b}", opener)
                if not ok: continue
                p.pg.keyboard.press('Enter'); p.pg.wait_for_timeout(700)
                p.pg.keyboard.press('Escape'); p.pg.wait_for_timeout(700)
                back = p.js("(s)=>{const a=document.activeElement;return !!a&&a!==document.body&&(a.matches(s)||!!a.closest(s))}", opener)
                still = p.js("!!document.querySelector('dialog[open], .k-palette.open, .nav.listen-open, .nav-drawer.open, .k-settings.open') || document.querySelector('.nav-toggle').getAttribute('aria-expanded')==='true'")
                if still: fails.append(f'{w}: Escape left {opener} open')
                elif not back: fails.append(f'{w}: focus lost after closing {opener} (now on ' + str(p.js("(()=>{const a=document.activeElement;return a?a.tagName+'.'+(a.className.baseVal??a.className):null})()")) + ')')
            # Tab stays inside an open dialog (the video viewer, the settings)
            for opener, box in [('#videos .vid-card-wrap .vid-play, #videos .vid-yt.vid-play', 'dialog[open]'), ('.k-settings-btn', 'dialog[open]')]:
                if 'vid' in opener: p.js("openSection('videos')"); p.pg.wait_for_timeout(900)
                ok = p.js("(s)=>{const b=[...document.querySelectorAll(s)].find(e=>e.getBoundingClientRect().width>0);if(!b)return false;b.scrollIntoView({block:'center',behavior:'instant'});b.focus();return true}", opener)
                if not ok: continue
                p.pg.keyboard.press('Enter'); p.pg.wait_for_timeout(1200)
                dlg = p.js("(s)=>{const d=[...document.querySelectorAll(s)].find(e=>e.getBoundingClientRect().width>0&&getComputedStyle(e).opacity!=='0'&&!e.inert);return d?(d.className.baseVal??d.className).toString().slice(0,30)||d.tagName:null}", box)
                if not dlg: continue
                out = []
                for i in range(25):
                    p.pg.keyboard.press('Tab')
                    inside = p.js("(s)=>{const a=document.activeElement;return !!a&&[...document.querySelectorAll(s)].some(d=>d.contains(a))}", box)
                    if not inside and p.js("document.activeElement===document.body"):   # (a modal dialog lets Tab pass to the browser's own bar, then back in)
                        p.pg.keyboard.press('Tab'); inside = p.js("(s)=>{const a=document.activeElement;return !!a&&[...document.querySelectorAll(s)].some(d=>d.contains(a))}", box)
                    if not inside: out.append(p.js("(()=>{const a=document.activeElement;return a?a.tagName+'.'+(a.className.baseVal??a.className).toString().slice(0,30):'none'})()")); break
                if out: fails.append(f'{w}: Tab leaves the open {dlg} to {out[0]}')
                p.pg.keyboard.press('Escape'); p.pg.wait_for_timeout(900)
            # the full player opened from the keyboard: focus goes in, Tab stays in, Escape shuts it and focus returns to its button
            p.js("openSection('music')"); p.pg.wait_for_timeout(900)
            if not p.js("!!document.querySelector('#music .rel-card.tracks-open')"): p.press('#music .rel-card:nth-of-type(2) .rel-tl-toggle', 1800)
            p.press('#music .rel-card.tracks-open .rel-track', 1500)
            p.js("document.getElementById('np-expand').focus()"); p.pg.keyboard.press('Enter'); p.pg.wait_for_timeout(1300)
            IN = "!!document.activeElement&&!!document.activeElement.closest('#fs-player')"
            if not p.js("document.getElementById('fs-player').classList.contains('open')"): fails.append(f'{w}: Enter on the player bar did not open the full player')
            elif not p.js(IN): fails.append(f'{w}: the full player opened without focus inside it')
            else:
                for i in range(25):
                    p.pg.keyboard.press('Tab')
                    if not p.js(IN) and p.js("document.activeElement===document.body"): p.pg.keyboard.press('Tab')
                    if not p.js(IN): fails.append(f'{w}: Tab leaves the full player'); break
                p.pg.keyboard.press('Escape'); p.pg.wait_for_timeout(1000)
                if p.js("document.getElementById('fs-player').classList.contains('open')"): fails.append(f'{w}: Escape did not shut the full player')
                elif p.js("document.activeElement.id") != 'np-expand': fails.append(f'{w}: focus not back on the player bar after the full player shut')
            p.js("document.getElementById('np-audio').pause()")
            fails += [f'{w}: {e}' for e in p.errs]
        except Exception as e: fails.append(f'{w}: crashed: {str(e)[:160]}')
        finally: p.close()
    return fails


def static_refs():
    """Every file a published page, stylesheet, manifest, content file or script names is itself published (GitHub Pages serves only tracked files)."""
    import html as H, subprocess
    from urllib.parse import urlsplit, unquote
    tracked = {f for f in subprocess.run(['git', '-C', ROOT, 'ls-files', '-co', '--exclude-standard'], capture_output=True, text=True).stdout.split('\n') if f and os.path.isfile(os.path.join(ROOT, f))}   # (what `git add -A` publishes)
    has = lambda p: p.lstrip('/') in tracked or p.lstrip('/') == '' or (p.strip('/') + '/index.html') in tracked
    attr = re.compile(r'''\b(href|src|poster|data-src|srcset|imagesrcset)\s*=\s*["']([^"']+)["']''', re.I)
    bad = set()
    for f in sorted(tracked):
        if f.startswith('shared/') or f == 'index-src.html' or not re.search(r'\.(html|css|webmanifest)$', f): continue
        t = open(os.path.join(ROOT, f), encoding='utf-8', errors='replace').read()
        mb = re.search(r'<base[^>]*href=["\']([^"\']+)', t)
        base = urlsplit(mb.group(1)).path if mb else '/' + (os.path.dirname(f) + '/' if os.path.dirname(f) else '')
        refs = [x for m in attr.finditer(t) for x in (H.unescape(m.group(2)).split(', ') if 'srcset' in m.group(1).lower() else [H.unescape(m.group(2))])]
        refs += re.findall(r'url\(\s*["\']?([^"\')]+)', t)
        for r in refs:
            r = re.sub(r'\s+[\d.]+[wx]$', '', r.strip()); u = urlsplit(r)
            if not r or r[0] in '#{$' or '${' in r or (u.scheme and u.scheme not in ('http', 'https')): continue
            if u.scheme and u.netloc not in ('ashstu.art', 'www.ashstu.art'): continue
            if not u.scheme and not re.search(r'[/.]', u.path): continue
            path = unquote(u.path if u.scheme or u.path.startswith('/') else os.path.normpath(base + u.path))
            if not has(path): bad.add(f'{f}: names {path}, which is not published')
    for f in sorted(tracked):
        if not re.match(r'(data\.[0-9a-f]+\.json|(main|kinetic|psyche|kit|fit)\.[0-9a-f]+\.js)$', f): continue
        for m in re.finditer(r'''["'(]((?:Images|Audio|Video Files|Videos|Fonts|Icons|Sounds)/[^"')]+?\.(?:webp|png|jpg|svg|m4a|mp3|mp4|webm|vtt|pdf|docx|zip|txt|woff2))["')]''', open(os.path.join(ROOT, f), encoding='utf-8').read()):
            v = unquote(m.group(1))
            if "'+" not in v and v not in tracked: bad.add(f'{f}: names {v}, which is not published')
    return sorted(bad)


def check_links(br, url):
    fails = static_refs()
    for path in ['#music', '#videos', '#contact', '#press-kit', '#nope', '#<script>', '#%E0%A4%A', '#%', '#' + 'x' * 8000, '#%3Cimg%20src%3Dx%20onerror%3Dwindow.__pwned%3D1%3E', '?glide=chip', '?q=%3Cscript%3E', 'music/', 'videos/', 'press-kit/', 'contact/', 'about/',
                 'lyrics/pretend/', 'lyrics/vcr/', 'albums/my-anima/', 'videos/vcr/', 'hi/', 'privacy/', 'lyrics/not-a-song/']:
        for w, h in [(390, 844), (1920, 1080)]:
            p = Page(br, url, w, h)
            try:
                resp = p.pg.goto(url + path, wait_until='load', timeout=60000); p.pg.wait_for_timeout(2500)
                st = resp.status if resp else 0
                if path == 'lyrics/not-a-song/':
                    if st != 404 and 'local' not in url: fails.append(f'{path}: status {st}, not 404')
                    continue
                if st >= 400: fails.append(f'{path} {w}: status {st}'); continue
                bad = [e for e in p.errs if not (path.startswith('lyrics/not') and '404' in e)]
                fails += [f'{path} {w}: {e}' for e in bad]
                sw = p.js('document.documentElement.scrollWidth')
                if sw > w + 1: fails.append(f'{path} {w}: sideways scroll {sw}')
            except Exception as e: fails.append(f'{path} {w}: crashed: {str(e)[:160]}')
            finally: p.close()
    # the lock screen's picture on a page of its own: every address the page hands the browser itself is the site's (a video's page
    # gave /videos/vcr/Video Files/... - read against the address bar, not the page's base - and the lock screen's picture 404'd)
    for path, act in [('videos/vcr/', '.k-settings-btn'), ('lyrics/pretend/', "#music .rel-card.tracks-open .rel-track"), ('albums/my-anima/', "#music .rel-card.tracks-open .rel-track")]:
        p = Page(br, url, 1440, 900)
        try:
            p.go(path, wait=2500)
            p.press(act, 2500); p.pg.keyboard.press('Escape'); p.pg.wait_for_timeout(500)
            arts = p.js("(navigator.mediaSession.metadata ? [...navigator.mediaSession.metadata.artwork].map(a => a.src) : [])")
            if not arts: fails.append(f'{path}: nothing playing, so no lock-screen picture to check')
            for a in sorted(set(arts)):
                st = p.js("(u)=>fetch(u).then(r=>r.status,()=>0)", a)
                if st != 200: fails.append(f'{path}: lock-screen picture {a[-60:]} answers {st}')
            p.js("document.querySelectorAll('audio, video').forEach(m => m.pause())")
            fails += [f'{path} lock screen: {e}' for e in p.errs]
        except Exception as e: fails.append(f'{path} lock screen: crashed: {str(e)[:160]}')
        finally: p.close()
    # every published picture: nothing about where or on what it was made (a phone photo went out with its GPS place), and a
    # photo whose maker is known names them (owner, 2026-12-26: "ensure all the image metadata is perfect for each image")
    try:
        sys.path.insert(0, os.path.join(ROOT, 'scripts')); import image_credits
        for pic, extra, wrong in image_credits.run(check=True):
            fails.append(f'{pic}: picture details - ' + '; '.join(x for x in ((('carries ' + ', '.join(extra[:6])) if extra else ''), (('lacks ' + ', '.join(wrong[:6])) if wrong else '')) if x))
    except Exception as e: fails.append(f'picture details: could not read ({str(e)[:160]})')
    return fails


PLAYER = """() => { const a = document.getElementById('np-audio'), b = document.getElementById('np-play'), bad = [];
  if (!a || !b) return bad;
  const lab = (b.getAttribute('aria-label') || b.textContent || '').trim(), playing = !a.paused && !a.ended;
  if (a.src && /pause/i.test(lab) && !playing && a.readyState >= 2 && !a.seeking) bad.push('player says Pause but is not playing');
  if (playing && /^play/i.test(lab)) bad.push('player says Play while playing');
  const rows = [...document.querySelectorAll('.rel-track.active:not(.is-paused)')].filter(r => !r.closest('.fold-ghost'));
  if (!playing && rows.length && a.readyState >= 2) bad.push('a song row shows playing while the player is stopped');
  if (playing && rows.length > 1) bad.push(rows.length + ' song rows show playing');
  return bad; }"""


def check_media(br, url):
    fails = []
    for w, h in [(390, 844), (1440, 900)]:
        p = Page(br, url, w, h)
        try:
            p.go(); p.js("openSection('music')"); p.pg.wait_for_timeout(900)
            p.press('#music .rel-card:nth-of-type(2) .rel-tl-toggle', 1800)
            p.press('#music .rel-card.tracks-open .rel-track', 2500)
            if not p.js("!document.getElementById('np-audio').paused"): fails.append(f'{w}: pressing a song did not play it')
            for i in range(9): p.js("document.getElementById('np-play').click()"); p.pg.wait_for_timeout(60)
            p.pg.wait_for_timeout(1500); fails += [f'{w} after 9 fast play/pause: {e}' for e in p.js(PLAYER)]
            for i in range(6): p.js("document.getElementById('np-next').click()"); p.pg.wait_for_timeout(80)
            for i in range(4): p.js("document.getElementById('np-prev').click()"); p.pg.wait_for_timeout(80)
            p.pg.wait_for_timeout(2500); fails += [f'{w} after fast next/previous: {e}' for e in p.js(PLAYER)]
            p.js("(()=>{const a=document.getElementById('np-audio');if(a.duration)a.currentTime=a.duration-0.3})()"); p.pg.wait_for_timeout(2500)
            fails += [f'{w} after a song ends: {e}' for e in p.js(PLAYER)]
            p.js("document.getElementById('np-audio').pause()"); p.pg.wait_for_timeout(500)
            # the video viewer opened and shut fast, by press and by Escape
            p.js("openSection('videos')"); p.pg.wait_for_timeout(900)
            vsel = '#videos .vid-card-wrap .vid-play, #videos .vid-yt.vid-play'
            for i in range(4):
                p.press(vsel, 150); p.pg.keyboard.press('Escape'); p.pg.wait_for_timeout(100)
            p.pg.wait_for_timeout(1500)
            if p.js("!!document.querySelector('.vid-lightbox.open, .vid-lightbox[open], dialog.mp[open]')"): fails.append(f'{w}: video viewer left open after fast open/Escape')
            if p.js("getComputedStyle(document.body).overflow==='hidden'||getComputedStyle(document.documentElement).overflow==='hidden'"): fails.append(f'{w}: page scroll left locked after the video viewer')
            p.press(vsel, 1500)
            for k in ['ArrowRight', 'ArrowRight', 'ArrowLeft', 'Escape']: p.pg.keyboard.press(k); p.pg.wait_for_timeout(350)
            if p.js("!!document.querySelector('.vid-lightbox.open, .vid-lightbox[open], dialog.mp[open]')"): fails.append(f'{w}: Escape did not close the video viewer')
            # (a picture the browser stopped fetching because the visitor moved on - a video switched within a fraction of a second - is the
            # browser doing its job; anywhere else an aborted fetch with no press behind it is a fault: see check_layout's 2560px cover)
            fails += [f'{w}: {e}' for e in p.errs + p.js(STATE) if not ('ERR_ABORTED' in e and re.search(r'\.(webp|jpg|png)', e))]
        except Exception as e: fails.append(f'{w}: crashed: {str(e)[:160]}')
        finally: p.close()
    # a song whose file does not come
    p = Page(br, url, 390, 844, block=r'\.(m4a|mp3)(\?|$)')
    try:
        p.go(); p.js("openSection('music')"); p.pg.wait_for_timeout(900)
        p.press('#music .rel-card:nth-of-type(2) .rel-tl-toggle', 1800); p.press('#music .rel-card.tracks-open .rel-track', 4000)
        st = p.js("(()=>{const b=document.getElementById('np-play');return [(b.getAttribute('aria-label')||'').trim(),!!document.querySelector('.rel-track.active:not(.is-paused)'),document.getElementById('np-audio').paused]})()")
        if st[1] or 'Pause' in st[0]: fails.append(f'audio missing: the page shows a song playing that cannot play ({st})')
        fails += [f'audio missing: {e}' for e in p.errs if 'pageerror' in e]
    except Exception as e: fails.append(f'audio missing: crashed: {str(e)[:160]}')
    finally: p.close()
    return fails + kit_covers(br, url) + seek_dot(br, url) + viewer_swipe(br, url)


SEEK_DOT = """(ids) => new Promise(done => { const a = document.getElementById('np-audio'), bad = [];
  for (const id of [ids[0], ids[1]]) { const e = document.getElementById(id), cs = getComputedStyle(e), pr = cs.transitionProperty.split(','), du = cs.transitionDuration.split(',');
    pr.forEach((q, i) => { q = q.trim(); if ((q === 'transform' || q === 'all') && parseFloat(du[i % du.length]) > 0) bad.push('#' + id + ' glides (' + q + ' ' + du[i % du.length].trim() + ')'); }); }
  const t = document.getElementById(ids[0]), f = document.getElementById(ids[1]); let n = 0, last = null, worst = 0, back = 0, fworst = 0;
  const step = () => { const w = t.offsetWidth, d = a.duration, x = new DOMMatrix(getComputedStyle(t).transform).m41, sx = new DOMMatrix(getComputedStyle(f).transform).a;
    if (d && w) { const want = a.currentTime / d * w, slack = w * .35 / d + 1; worst = Math.max(worst, Math.abs(x - want) - slack); fworst = Math.max(fworst, Math.abs(sx * f.offsetWidth - x / w * f.offsetWidth));
      if (last !== null && x < last - .5) back = Math.max(back, last - x); last = x; }
    if (++n < 150) requestAnimationFrame(step); else {
      if (a.paused) bad.push('the song stopped while watching');
      if (worst > 0) bad.push('#' + ids[0] + ' strays ' + worst.toFixed(1) + 'px from where the song is');
      if (back > 0) bad.push('#' + ids[0] + ' jumped back ' + back.toFixed(1) + 'px while playing');
      if (fworst > 1) bad.push('#' + ids[1] + ' and its dot part by ' + fworst.toFixed(1) + 'px');
      done(bad); } };
  requestAnimationFrame(step); })"""


def viewer_swipe(br, url):
    """A finger drawn sideways across the viewer goes to the next file (to the left) or the one before (to the right), as its Next and Previous
    do: the kit's photos, videos and documents, the Videos section's videos (owner, 2026-12-29: "add swipe functionality to the epk items, and
    all groups of media in a row"). Up and down, a short drag, a drag along a video's time bar and a lone picture change nothing."""
    fails = []; p = Page(br, url, 390, 844); c = p.ctx.new_cdp_session(p.pg)
    T = "(() => { const m = document.querySelector('dialog.mp[open]'); return m ? m.querySelector('.mp-title').textContent.trim() : '(shut)'; })()"
    def swipe(x, y, dx, dy=0):
        c.send('Input.dispatchTouchEvent', {'type': 'touchStart', 'touchPoints': [{'x': x, 'y': y}]})
        for i in range(1, 11): c.send('Input.dispatchTouchEvent', {'type': 'touchMove', 'touchPoints': [{'x': x + dx * i / 10, 'y': y + dy * i / 10}]}); p.pg.wait_for_timeout(16)
        c.send('Input.dispatchTouchEvent', {'type': 'touchEnd', 'touchPoints': []}); p.pg.wait_for_timeout(1200)
        return p.js(T)
    def there(what, got, want):
        if got != want: fails.append(f'viewer swipe: {what}: shows "{got}", not "{want}"')
    try:
        p.go(); p.js("openSection('epk')"); p.pg.wait_for_timeout(1500)
        # (the kit's photos: on from the first, back again, and back once more onto the kit's last video - its files are one list)
        p.js("document.querySelector('#epk .epk-shot img').closest('a,button').click()"); p.pg.wait_for_timeout(1500)
        a = p.js(T); p.js("document.querySelector('dialog.mp .mp-next').click()"); p.pg.wait_for_timeout(1200); b = p.js(T)
        p.js("document.querySelector('dialog.mp .mp-prev').click()"); p.pg.wait_for_timeout(1200)
        p.js("document.querySelector('dialog.mp .mp-prev').click()"); p.pg.wait_for_timeout(1500); v = p.js(T)
        p.js("document.querySelector('dialog.mp .mp-next').click()"); p.pg.wait_for_timeout(1500)
        if len({a, b, v}) < 3 or '(shut)' in (a, b, v): fails.append(f'viewer swipe: Next and Previous did not give three files to compare ({a} / {b} / {v})')
        there('a photo, drawn up', swipe(195, 500, 0, -200), a); there('a photo, drawn 40px', swipe(195, 420, -40), a)
        there('a photo, drawn left', swipe(195, 420, -200), b); there('the next photo, drawn right', swipe(195, 420, 200), a)
        there('the first photo, drawn right', swipe(195, 420, 200), v); there('the kit video, drawn left', swipe(195, 420, -200), a)
        p.pg.keyboard.press('Escape'); p.pg.wait_for_timeout(700)
        # (the kit's documents)
        p.js("document.querySelector('#epk .epk-sheet-row button, #epk .epk-sheet-row a').click()"); p.pg.wait_for_timeout(2000)
        a = p.js(T); p.js("document.querySelector('dialog.mp .mp-next').click()"); p.pg.wait_for_timeout(1500); b = p.js(T); p.js("document.querySelector('dialog.mp .mp-prev').click()"); p.pg.wait_for_timeout(1500)
        if a == b or '(shut)' in (a, b): fails.append(f'viewer swipe: the documents gave nothing to compare ({a} / {b})')
        there('a document, drawn up', swipe(195, 400, 0, -200), a); there('a document, drawn left', swipe(195, 420, -200), b); there('the next document, drawn right', swipe(195, 420, 200), a)
        p.pg.keyboard.press('Escape'); p.pg.wait_for_timeout(700)
        # (the Videos section's videos; a drag along the foot of the picture is the time bar's)
        p.js("openSection('videos')"); p.pg.wait_for_timeout(1200); p.js("document.querySelector('#videos .vid-play').click()"); p.pg.wait_for_timeout(2000)
        a = p.js(T); p.js("document.querySelector('dialog.mp .mp-next').click()"); p.pg.wait_for_timeout(1500); b = p.js(T); p.js("document.querySelector('dialog.mp .mp-prev').click()"); p.pg.wait_for_timeout(1500)
        r = p.js("(() => { const r = document.getElementById('lb-video').getBoundingClientRect(); return [r.y, r.height]; })()")
        if a == b or '(shut)' in (a, b): fails.append(f'viewer swipe: the videos gave nothing to compare ({a} / {b})')
        there('a video, drawn along its time bar', swipe(195, r[0] + r[1] - 10, -200), a)
        there('a video, drawn left', swipe(195, r[0] + r[1] * .3, -200), b); there('the next video, drawn right', swipe(195, r[0] + r[1] * .3, 200), a)
        p.pg.keyboard.press('Escape'); p.pg.wait_for_timeout(700)
        # (the painting is alone: nothing to go to)
        p.js("openSection('music')"); p.pg.wait_for_timeout(1500); p.js("document.querySelector('#music .rel-tl-toggle').click()"); p.pg.wait_for_timeout(2600)   # (the painting is behind View on its line in its song's row in My Anima: owner, 2026-12-31)
        p.js("document.querySelector('.song-art-view').click()"); p.pg.wait_for_timeout(1200); a = p.js(T)
        there('the painting, drawn left', swipe(195, 420, -200), a)
        fails += [f'viewer swipe: {e}' for e in p.errs]
    except Exception as e: fails.append(f'viewer swipe: crashed: {str(e)[:160]}')
    finally: p.close()
    return fails


def seek_dot(br, url):
    """While a song plays, the progress dot and line on the small bar and in the full player sit where the song is on every
    frame, never jump back, and take each place as written: an iPhone drew each .15s glide's first frames on the dot's
    translateX(n%) from the wrong place, so it flickered four times a second (owner, 2026-12-24, screen recording)."""
    fails = []
    for w, h in [(390, 844), (1440, 900)]:
        p = Page(br, url, w, h)
        try:
            p.go(); p.js("openSection('music')"); p.pg.wait_for_timeout(900)
            p.press('#music .rel-card:nth-of-type(2) .rel-tl-toggle', 1800)
            p.press('#music .rel-card.tracks-open .rel-track', 2500)
            if p.js("document.getElementById('np-audio').paused"): fails.append(f'{w}: pressing a song did not play it'); continue
            p.js("(() => { const a = document.getElementById('np-audio'); a.muted = true; a.currentTime = a.duration * .4; })()"); p.pg.wait_for_timeout(1200)
            fails += [f'{w} small bar: {b}' for b in p.js(SEEK_DOT, ['np-thumb', 'np-fill'])]
            p.js("document.getElementById('np-expand').click()"); p.pg.wait_for_timeout(1300)
            fails += [f'{w} player: {b}' for b in p.js(SEEK_DOT, ['fs-thumb', 'fs-fill'])]
            fails += [f'{w}: {e}' for e in p.errs]
        except Exception as e: fails.append(f'{w}: {str(e)[:200]}')
        finally: p.close()
    return fails


KIT_COVER = """() => { const it = pState.playlist[pState.plIdx], rel = it && RELEASE_LIST[it.releaseIdx]; if (!rel) return {title: '', bad: ['nothing playing']};
  const f = s => decodeURI((s || '').split('?')[0]).split('/').pop(), own = [rel.art, rel.art2x].filter(Boolean).map(f), bad = [];
  const fsr = document.getElementById('fs-player').getBoundingClientRect(), up = fsr.top < innerHeight / 2 && fsr.bottom > innerHeight / 2;
  const fa = up ? document.querySelector('#fs-art-wrap img') : null, na = document.getElementById('np-art');
  if (fa && !fa.hidden && fa.getClientRects().length && own.indexOf(f(fa.currentSrc || fa.src)) < 0) bad.push('player cover ' + f(fa.currentSrc || fa.src));
  if (fa && !fa.hidden && fa.alt && fa.alt.indexOf(rel.name) < 0) bad.push('player cover named ' + fa.alt);
  if (na && na.getClientRects().length && own.indexOf(f(na.currentSrc || na.src)) < 0) bad.push('bar cover ' + f(na.currentSrc || na.src));
  const st = !up ? [] : [...document.querySelectorAll('#fs-stores a')].filter(a => a.getClientRects().length && a.getAttribute('aria-label').indexOf(rel.name) < 0);
  if (st.length) bad.push('Listen on names ' + st[0].getAttribute('aria-label'));
  const al = document.getElementById('np-album'); if (al && al.textContent.trim() !== rel.name) bad.push('bar album name ' + al.textContent.trim());
  const ms = navigator.mediaSession && navigator.mediaSession.metadata;
  if (ms) { if (ms.album !== rel.name) bad.push('lock screen album ' + ms.album); if (ms.title !== it.title) bad.push('lock screen title ' + ms.title);
    const aw = (ms.artwork || [])[0]; if (!aw || own.indexOf(f(aw.src)) < 0) bad.push('lock screen cover ' + (aw ? f(aw.src) : 'none')); }
  return {title: it.title, rel: rel.name, bad}; }"""


def kit_covers(br, url):
    """The press kit's songs come from several albums: whichever way the visitor moves through them - a swipe on the player or on the
    small bar (finger, or a mouse drag), Next or Previous on either - every cover shown is the playing song's own album's, its name
    and its Listen on links too (owner, 2026-12-23: "when swiping through the epk songs, the album cover does not change")."""
    fails = []
    for w, h in [(390, 844), (1440, 900)]:
        p = Page(br, url, w, h); c = p.ctx.new_cdp_session(p.pg)
        def drag(sel, dx):
            r = p.js("(s) => { const r = document.querySelector(s).getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; }", sel)
            if p.mob:
                c.send('Input.dispatchTouchEvent', {'type': 'touchStart', 'touchPoints': [{'x': r[0], 'y': r[1]}]})
                for i in range(1, 11): c.send('Input.dispatchTouchEvent', {'type': 'touchMove', 'touchPoints': [{'x': r[0] + dx * i / 10, 'y': r[1]}]}); p.pg.wait_for_timeout(16)
                c.send('Input.dispatchTouchEvent', {'type': 'touchEnd', 'touchPoints': []})
            else:
                p.pg.mouse.move(r[0], r[1]); p.pg.mouse.down()
                for i in range(1, 11): p.pg.mouse.move(r[0] + dx * i / 10, r[1]); p.pg.wait_for_timeout(16)
                p.pg.mouse.up()
        try:
            p.go(); p.js("openSection('epk')"); p.pg.wait_for_timeout(1200)
            n = p.js("document.querySelectorAll('#epk .rel-track').length")
            if n < 2: fails.append(f'{w}: the press kit has {n} songs'); continue
            p.pg.locator('#epk .rel-track .mq-name').first.click(); p.pg.wait_for_timeout(2000)   # (on the song's name: the album's name in the row is a link to the album)
            if not p.js("!!(window.pState && pState.kit)"): fails.append(f'{w}: pressing a press kit song did not play it'); continue
            seen = set()
            def look(how, moved=True):
                p.pg.wait_for_timeout(900); r = p.js(KIT_COVER); seen.add(r.get('rel'))
                if moved and r['title'] == look.last: fails.append(f'{w}: {how} did not change the song ({r["title"]})')
                fails.extend(f'{w}: after {how} ({r["title"]}, from {r.get("rel")}): {b}' for b in r['bad']); look.last = r['title']
            look.last = None; look('pressing the first kit song')
            p.js("document.getElementById('np-expand').click()"); p.pg.wait_for_timeout(1300)
            look('opening the player', False)
            for k in range(n - 1): drag('#fs-art-wrap', -200); look(f'swipe {k + 1} to the next song on the player')
            drag('#fs-art-wrap', 200); look('a swipe back on the player')
            p.js("document.getElementById('fs-prev').click()"); look('Previous on the player')
            p.js("document.getElementById('fs-next').click()"); look('Next on the player')
            p.pg.keyboard.press('Escape'); p.pg.wait_for_timeout(900)
            if p.js("!!document.querySelector('#fs-art-wrap img') && document.querySelector('#fs-art-wrap img').getClientRects().length > 0 && document.getElementById('fs-player').getBoundingClientRect().top < innerHeight / 2"): fails.append(f'{w}: Escape did not close the player')
            drag('#np-expand', 200); look('a swipe back on the small bar')
            p.js("document.getElementById('np-next').click()"); look('Next on the small bar')
            if len(seen - {None}) < 2: fails.append(f'{w}: the kit songs moved through came from one album only ({seen}): nothing proven')
            fails += [f'{w}: {e}' for e in p.errs]
        except Exception as e: fails.append(f'{w} kit covers: crashed: {str(e)[:160]}')
        finally: p.close()
    return fails


def check_storage(br, url):
    """Saved settings that throw when touched (some private-browsing modes) or are full."""
    fails = []
    for name, init in [('storage throws', "for(const k of ['localStorage','sessionStorage'])Object.defineProperty(window,k,{get(){throw new DOMException('denied','SecurityError')}});"),
                       ('storage full', "const _s=Storage.prototype.setItem;Storage.prototype.setItem=function(){throw new DOMException('full','QuotaExceededError')};")]:
        p = Page(br, url, 390, 844); p.pg.add_init_script(init)
        try:
            p.go()
            p.press('#featured-open', 2000)
            if not p.js("document.getElementById('music').classList.contains('sec-open')"): fails.append(f'{name}: Expand does nothing')
            p.press('.k-settings-btn, .nav-toggle', 900); p.pg.keyboard.press('Escape')
            fails += [f'{name}: {e}' for e in p.errs]
        except Exception as e: fails.append(f'{name}: crashed: {str(e)[:160]}')
        finally: p.close()
    # saved values the page did not write in that shape: every key the site keeps, set to garbage, null, a list, a huge string, markup
    KL = ['ash_vol', 'ash_dl_fmt', 'ash_dl_parts', 'fs-lyrics', 'glide', 'k-keys', 'k-sounds', 'psy-fx']; KS = ['ash_time', 'ash_src', 'ash_track', 'ash_album']
    for v in ['garbage', 'null', '[]', '-1', 'NaN', '{"a":', '"str"', 'x' * 20000, '<img src=x onerror=window.__pwned=1>', '{"__proto__":{"polluted":1}}']:
        p = Page(br, url, 390, 844)
        p.pg.add_init_script("(()=>{const v=%s;for(const k of %s)try{localStorage.setItem(k,v)}catch(e){}for(const k of %s)try{sessionStorage.setItem(k,v)}catch(e){}})()" % (json.dumps(v), json.dumps(KL), json.dumps(KS)))
        try:
            p.go(); p.js("openSection('music')"); p.pg.wait_for_timeout(900)
            p.press('#music .rel-card:nth-of-type(2) .rel-tl-toggle', 1800); p.press('#music .rel-card.tracks-open .rel-track', 2500)
            if p.js("document.getElementById('np-audio').paused"): fails.append(f'saved value {v[:12]!r}: a pressed song does not play')
            p.js("openSection('epk')"); p.pg.wait_for_timeout(1000); p.press('#epk .epk-zip, #epk .btn-epk-dl', 1500)
            if p.js("!!window.__pwned || ({}).polluted"): fails.append(f'saved value {v[:12]!r}: ran as code')
            fails += [f'saved value {v[:12]!r}: {e}' for e in p.errs + p.js(PLAYER) + p.js(STATE)]
        except Exception as e: fails.append(f'saved value {v[:12]!r}: crashed: {str(e)[:160]}')
        finally: p.close()
    # the content file arriving as something else (an error page, half a file)
    for name, body in [('data is an error page', '<html><body>502 Bad Gateway</body></html>'), ('data is cut short', '{"releases":[{"name":"x"'), ('data is empty', '')]:
        p = Page(br, url, 390, 844)
        p.pg.route(re.compile(r'/data\.[0-9a-f]+\.json'), (lambda b: lambda r: r.fulfill(status=200, body=b, content_type='application/json'))(body))
        try:
            p.go(wait=4000)
            if p.js("document.querySelectorAll('#releases-grid .rel-card').length") < 1: fails.append(f'{name}: the albums are gone')
            p.press('#featured-open', 1800)
            if not p.js("document.getElementById('music').classList.contains('sec-open')"): fails.append(f'{name}: Expand does nothing')
            fails += [f'{name}: {e}' for e in p.errs if 'pageerror' in e]
        except Exception as e: fails.append(f'{name}: crashed: {str(e)[:160]}')
        finally: p.close()
    return fails


def check_failures(br, url):
    """Every action that needs the network says so when the network fails: no silent failure, nothing left busy."""
    fails = []
    # contact form: a send that fails, and one that works (never really sent)
    for name, mode in [('send fails', 'abort'), ('send refused', 'refuse'), ('send works', 'ok')]:
        p = Page(br, url, 390, 844)
        p.pg.unroute(re.compile(r'formsubmit|formspree|/contact-send'))
        sent = []
        p.pg.route(re.compile(r'formspree|formsubmit'), (lambda m: lambda r: sent.append(1) or (r.abort() if m == 'abort' else r.fulfill(status=422 if m == 'refuse' else 200, body='{"ok":false}' if m == 'refuse' else '{"ok":true}', content_type='application/json')))(mode))
        try:
            p.go(); p.js("openSection('contact')"); p.pg.wait_for_timeout(1000)
            p.js("""(()=>{const f=document.querySelector('#contact form');for(const i of f.querySelectorAll('input:not([type=hidden]):not(.cf-trap), textarea')){i.value=i.type==='email'?'test@example.com':'Stress test'}})()""")
            p.press('#contact form .cf-send', 0)
            if mode == 'ok':   # (one message for any number of fast presses)
                xy = p.js("(()=>{const q=document.querySelector('#contact form .cf-send').getBoundingClientRect();return [q.x+q.width/2,q.y+q.height/2]})()")
                for i in range(5): p.pg.touchscreen.tap(*xy); p.pg.wait_for_timeout(40)
            p.pg.wait_for_timeout(3000)
            if mode == 'ok' and len(sent) != 1: fails.append(f'contact {name}: {len(sent)} messages sent for one message pressed 6 times')
            st = p.js("(()=>{const f=document.querySelector('#contact form'),s=f.querySelector('.cf-status'),d=document.getElementById('cf-done');return {txt:s.textContent.trim(),err:s.className.includes('err'),busy:f.getAttribute('aria-busy'),dis:f.querySelector('.cf-send').disabled,ro:[...f.querySelectorAll('textarea')].some(t=>t.readOnly),done:d&&!d.hidden}})()")
            if mode == 'ok' and not st['done']: fails.append(f'contact {name}: no "sent" message ({st})')
            if mode != 'ok' and (not st['txt'] or not st['err']): fails.append(f'contact {name}: no error shown ({st})')
            if mode != 'ok' and (st['busy'] or st['dis'] or st['ro']): fails.append(f'contact {name}: form left busy ({st})')
            fails += [f'contact {name}: {e}' for e in p.errs if 'pageerror' in e]
        except Exception as e: fails.append(f'contact {name}: crashed: {str(e)[:160]}')
        finally: p.close()
    # a video whose file does not come
    p = Page(br, url, 390, 844, block=r'\.(mp4|webm)(\?|$)')
    try:
        p.go(); p.js("openSection('videos')"); p.pg.wait_for_timeout(900)
        p.press('#videos .vid-card-wrap .vid-play, #videos .vid-yt.vid-play', 9000)
        st = p.js("(()=>{const e=document.getElementById('lb-error'),v=document.getElementById('lb-video');return {err:!!e&&!e.hidden&&e.getBoundingClientRect().height>0,playing:!!v&&!v.paused&&v.readyState>2}})()")
        if not st['err'] and not st['playing']: fails.append(f'video missing: the viewer shows nothing - no picture, no error ({st})')
        fails += [f'video missing: {e}' for e in p.errs if 'pageerror' in e]
    except Exception as e: fails.append(f'video missing: crashed: {str(e)[:160]}')
    finally: p.close()
    # the press kit's download with its files failing
    p = Page(br, url, 1440, 900, block=r'/Images/press-kit/|/Audio/')
    try:
        p.go(); p.js("openSection('epk')"); p.pg.wait_for_timeout(1200)
        p.press('#epk .epk-zip, #epk .btn-epk-dl', 2500)
        if p.js("!!document.querySelector('dialog.kit-fmt[open]')"): p.press('dialog.kit-fmt[open] .kf-go', 12000)
        st = p.js("(()=>{const s=document.querySelector('#epk .epk-progress');return {txt:s?s.textContent.trim():'',busy:[...document.querySelectorAll('#epk [aria-busy=true]')].length}})()")
        if not re.search(r'could not|couldn', st['txt'], re.I): fails.append(f'press kit files missing: no error shown ({st})')
        if st['busy']: fails.append(f'press kit files missing: left busy ({st})')
        fails += [f'press kit files missing: {e}' for e in p.errs if 'pageerror' in e]
    except Exception as e: fails.append(f'press kit files missing: crashed: {str(e)[:160]}')
    finally: p.close()
    return fails


def check_flows(br, url):
    fails = []
    # search: a song's name leads to it
    for w, h in [(390, 844), (1440, 900)]:
        p = Page(br, url, w, h)
        try:
            p.go(); SIG = "location.href+'|'+document.querySelectorAll('.sec-open,.tracks-open,.rel-lyrics-toggle.open').length+'|'+!document.getElementById('np-audio').paused"
            before = p.js(SIG)
            vis = "[...document.querySelectorAll('.k-palette-input, .k-si-input')].find(e=>e.getBoundingClientRect().width>0)"
            if not p.press('.k-search-btn', 700) or not p.js('!!' + vis):
                p.press('.nav-toggle', 900)
                p.js("(()=>{const b=[...document.querySelectorAll('.k-menu-link')].find(e=>/search/i.test(e.textContent)&&e.getBoundingClientRect().width>0);if(b)b.setAttribute('data-st-search','')})()")
                p.press('[data-st-search]', 900)
            if not p.js('!!' + vis): fails.append(f'{w}: no search field reachable')
            else:
                p.js("(()=>{const i=" + vis + ";i.focus()})()"); p.pg.keyboard.type('pretend', delay=30); p.pg.wait_for_timeout(900)
                if not p.js("[...document.querySelectorAll('[role=option], .k-opt')].some(e=>e.getBoundingClientRect().height>0&&/pretend/i.test(e.textContent))"): fails.append(f'{w}: searching "pretend" lists no result')
                # every song, album and video, searched by its full name, lowercased and by its first half, is among the first 8 results
                # (videos were read from a hidden copy of each card with no name: no video could be found by its title)
                rel = json.load(open(os.path.join(ROOT, 'releases.json'))); vids = json.load(open(os.path.join(ROOT, 'videos.json')))
                for kind, n in [('song', t['title']) for r in rel for t in r.get('tracks', [])] + [('album', r['name']) for r in rel] + [('video', v['title']) for v in vids]:
                    for q in (n, n.lower(), n[:max(4, len(n) // 2)]):
                        F = "(n)=>{const norm=s=>s.toLowerCase().replace(/[^a-z0-9]/g,'');return [...document.querySelectorAll('[role=option], .k-opt')].filter(e=>e.getBoundingClientRect().height>0).slice(0,8).some(e=>norm(e.textContent).includes(norm(n))&&(%s))}" % ("/video/i.test(e.textContent)&&!e.matches('[data-line]')" if kind == 'video' else 'true')
                        p.js("(q)=>{const i=" + vis + ";i.value=q;i.dispatchEvent(new Event('input',{bubbles:true}))}", q)
                        if not p.js(F, n): p.pg.wait_for_timeout(300)
                        if not p.js(F, n): fails.append(f'{w}: searching {q!r} does not list the {kind} {n!r}')
                p.js("(q)=>{const i=" + vis + ";i.value='';i.dispatchEvent(new Event('input',{bubbles:true}))}", ''); p.pg.keyboard.type('pretend', delay=30); p.pg.wait_for_timeout(900)
                p.pg.keyboard.press('Enter'); p.pg.wait_for_timeout(2500)
                if p.js(SIG) == before: fails.append(f'{w}: Enter on the first result does nothing')
            fails += [f'{w} search: {e}' for e in p.errs]
        except Exception as e: fails.append(f'{w} search: crashed: {str(e)[:160]}')
        finally: p.close()
    # a phone turned sideways with an album open, and back
    p = Page(br, url, 390, 844)
    try:
        p.go(); p.js("openSection('music')"); p.pg.wait_for_timeout(900); p.press('#music .rel-card:nth-of-type(2) .rel-tl-toggle', 1800)
        for w, h in [(844, 390), (390, 844), (932, 430), (360, 740)]:
            p.pg.set_viewport_size({'width': w, 'height': h}); p.pg.wait_for_timeout(1500)
            fails += [f'turned to {w}x{h}: {e}' for e in p.js(STATE) + [x for x in p.js(LAYOUT) if 'Listen' not in x and 'name' not in x and '44px' not in x]]
        fails += [f'turning: {e}' for e in p.errs]
    except Exception as e: fails.append(f'turning: crashed: {str(e)[:160]}')
    finally: p.close()
    # the page frozen in the middle of a glide (a phone locked, the tab put away) and woken: every glide finishes, nothing left over
    for w in (390, 1920):
        p = Page(br, url, w, 900)
        try:
            p.go(); p.js("openSection('music')"); p.pg.wait_for_timeout(1200); c = p.ctx.new_cdp_session(p.pg)
            for idx in (2, 3, 2, 1):
                p.press(f'#music .rel-card:nth-of-type({idx}) .rel-tl-toggle', 150)
                c.send('Page.setWebLifecycleState', {'state': 'frozen'}); p.pg.wait_for_timeout(1500)
                c.send('Page.setWebLifecycleState', {'state': 'active'}); p.pg.wait_for_timeout(3000)
                fails += [f'frozen mid-glide {w} album {idx}: {e}' for e in p.js(STATE)]
            fails += [f'frozen mid-glide {w}: {e}' for e in p.errs]
        except Exception as e: fails.append(f'frozen mid-glide {w}: crashed: {str(e)[:160]}')
        finally: p.close()
    # Back and Forward after moving between parts of the page
    p = Page(br, url, 1440, 900)
    try:
        p.go('#music')
        for sel in ['.nav-links a[href="#videos"], a[href="#videos"]', '.nav-links a[href="#contact"], a[href="#contact"]']:
            p.press(sel, 1200)
        for k in ['back', 'back', 'forward']:
            getattr(p.pg, 'go_' + k)(); p.pg.wait_for_timeout(1500)
        fails += [f'back/forward: {e}' for e in p.errs + p.js(STATE)]
    except Exception as e: fails.append(f'back/forward: crashed: {str(e)[:160]}')
    finally: p.close()
    # Music shut by its own Close with an album open: the album shuts too (it stayed "expanded", hidden, inside the shut section)
    for w, h in [(390, 844), (1440, 900)]:
        p = Page(br, url, w, h)
        try:
            p.go(); p.js("openSection('music')"); p.pg.wait_for_timeout(1000)
            p.press('#music .rel-card:nth-of-type(2) .rel-tl-toggle', 1800); p.press('#music .sec-toggle', 2500)
            n = p.js("document.querySelectorAll('#releases-grid .rel-card.tracks-open, #releases-grid .rel-tl-toggle[aria-expanded=true]').length")
            if n: fails.append(f'{w}: Music shut with an album open: {n} album parts still say open')
            fails += [f'{w} Music shut: {e}' for e in p.errs + p.js(STATE)]
        except Exception as e: fails.append(f'{w} Music shut: crashed: {str(e)[:160]}')
        finally: p.close()
    # an address's section changed with another section open above it (Back, Forward, a typed #): the page lands on the section
    # (the browser scrolled by the old layout before the section opened and the one above shut: Music landed 888px down)
    for w, h in [(390, 844), (1440, 900)]:
        p = Page(br, url, w, h)
        try:
            p.go()
            TOP = "(id)=>{const t=document.getElementById(id).getBoundingClientRect().top,n=document.querySelector('.nav').getBoundingClientRect().bottom;return Math.round(t-n)}"
            for pre, to in [('contact', 'music'), ('music', 'videos'), ('videos', 'contact')]:
                p.js("(h)=>{location.hash=h}", '#' + pre); p.pg.wait_for_timeout(2000)
                p.js("(h)=>{location.hash=h}", '#' + to); p.pg.wait_for_timeout(2000)
                d = p.js(TOP, to)
                end = p.js("()=>scrollY+innerHeight>=document.documentElement.scrollHeight-2")   # (Contact is the last section: the page can end before it reaches the toolbar, and then it must be at its very end)
                if not (-40 <= d <= 120 or (d > 120 and end)): fails.append(f'{w}: #{pre} then #{to}: {to} lands {d}px from the toolbar')
            p.pg.go_back(); p.pg.wait_for_timeout(2000)
            d = p.js(TOP, 'videos')
            if not -40 <= d <= 120: fails.append(f'{w}: Back to #videos: it lands {d}px from the toolbar')
            fails += [f'{w} hash: {e}' for e in p.errs + p.js(STATE)]
        except Exception as e: fails.append(f'{w} hash: crashed: {str(e)[:160]}')
        finally: p.close()
    # a shut section's picture strip is filled on every load, however the scripts and the cards race (it had waited for a load event already gone)
    for k, (w, h, slow) in enumerate([(390, 844, False)] * 4 + [(390, 844, True), (1440, 900, False), (1440, 900, True)]):
        p = Page(br, url, w, h, slow=slow)
        try:
            p.go(wait=0)
            p.pg.wait_for_function("['music','videos'].every(id=>document.querySelector('#'+id+' .sec-peek .sec-peek-track > img'))", timeout=15000 if slow else 6000)
        except Exception as e: fails.append(f'strip: load {k + 1} at {w}px{" slow" if slow else ""}: a shut section\'s pictures never came ({str(e)[:80]})')
        finally: p.close()
    # (one press, one change: an album's Play plays it and leaves the albums as they are - it shut every album, so Play pressed in an open album folded it away)
    OPEN = "[...document.querySelectorAll('#releases-grid > .rel-card')].map(c => c.classList.contains('tracks-open') ? 1 : 0).join('')"
    for w, h in [(390, 844), (1440, 900)]:
        p = Page(br, url, w, h)
        try:
            p.go(); p.js("openSection('music')"); p.pg.wait_for_timeout(800)
            p.press('#music .rel-card:nth-of-type(2) .rel-tl-toggle', 2500); a = p.js(OPEN)
            for k in (2, 3):
                p.press(f'#music .rel-card:nth-of-type({k}) .rel-play-overlay', 1500); b = p.js(OPEN)
                if b != a: fails.append(f'{w}x{h}: album {k}\'s Play changed which albums are open: {a} -> {b}')
                if p.js("document.getElementById('np-audio').paused"): fails.append(f'{w}x{h}: album {k}\'s Play did not play')
            fails += [f'{w}x{h}: {e}' for e in p.errs + p.js(STATE)]
        except Exception as e: fails.append(f'{w}x{h} Play: crashed: {str(e)[:160]}')
        finally: p.close()
    return fails


TRACK = """() => { window.__rows = []; const t0 = performance.now(), cards = [...document.querySelectorAll('#releases-grid > .rel-card')];
  const f = () => { window.__rows.push([performance.now() - t0, !!document.querySelector('.fold-now, .fold-ghost, .xf-ghost') || (window._glidesOn || 0) > 0, cards.map(c => { const l = c.querySelector('.rel-listen'), b = c.querySelector('.rel-btns'), r = l ? l.getBoundingClientRect() : null, q = b ? b.getBoundingClientRect() : null;
      return r ? [r.left, r.top, r.width, r.height, q ? q.top : 0] : null; })]); if (performance.now() - t0 < 3000) requestAnimationFrame(f); }; requestAnimationFrame(f); }"""


def check_bounce(br, url):
    """Every album's Listen-on row and buttons, frame by frame, as an album opens and shuts: they may move in one direction only, and nothing
    may move once the glide is over (the "streaming row bounces after closing" class: parts measured before the album had its final shape)."""
    fails = []
    for w, h in [(390, 844), (820, 1180), (1280, 800), (1920, 1080)]:
        for thr in (1, 4):
            p = Page(br, url, w, h)
            try:
                p.go(); p.js("openSection('music')"); p.pg.wait_for_timeout(1200)
                if thr > 1: p.ctx.new_cdp_session(p.pg).send('Emulation.setCPUThrottlingRate', {'rate': thr})
                for idx in (2, 3, 1):
                    sel = f'#music .rel-card:nth-of-type({idx}) .rel-tl-toggle'
                    for step in ('open', 'close'):
                        p.scroll_to(sel); p.pg.wait_for_timeout(600 * thr)
                        xy = p.js("(s)=>{const q=document.querySelector(s).getBoundingClientRect();return [q.x+q.width/2,q.y+q.height/2]}", sel)
                        p.js(TRACK); (p.pg.touchscreen.tap if p.mob else p.pg.mouse.click)(*xy); p.pg.wait_for_timeout(3200 + 400 * thr)
                        F = p.js('window.__rows')
                        for ci in range(len(F[0][2])):
                            seq = [(t, g, c[ci]) for t, g, c in F if c[ci]]
                            if len(seq) < 3: continue
                            # (frame to frame: vertical move, height change, button row move; 'quiet' when no glide ran in either frame)
                            dys = [(t1, round(b[1] - a[1], 2), round(b[3] - a[3], 2), round(b[4] - a[4], 2), not g0 and not g1) for (t0, g0, a), (t1, g1, b) in zip(seq, seq[1:])]
                            mv = [d for d in dys if abs(d[1]) > .6 or abs(d[2]) > .6 or abs(d[3]) > .6]
                            if not mv: continue
                            started = any(g for t, g, c in seq)
                            ys = [d[1] for d in mv if abs(d[1]) > .6]
                            rev = sum(1 for a, b in zip(ys, ys[1:]) if a * b < 0)
                            late = [d[:4] for d in mv if d[4] and started and d[0] > seq[[i for i, x in enumerate(seq) if x[1]][-1]][0]]
                            tag = f'{w}x{h}{" cpu" + str(thr) + "x" if thr > 1 else ""} {step} album {idx}: album {ci + 1}'
                            if rev: fails.append(f'{tag} Listen-on row reverses {rev}x: {[d[1] for d in mv][:12]}')
                            if late: fails.append(f'{tag} moves after its glide was over: {late[:3]}')
                            if any(abs(d[2]) > .6 for d in mv[1:]): fails.append(f'{tag} Listen-on row changes height mid-glide: {[d[2] for d in mv[1:] if abs(d[2]) > .6][:4]}')
                fails += [f'{w}x{h}: {e}' for e in p.errs]
            except Exception as e: fails.append(f'{w}x{h}: crashed: {str(e)[:160]}')
            finally: p.close()
    return fails


def check_scroll(br, url):
    """The visitor's own scroll is never undone: right after a press (a song, an album's bar), the keys that scroll, a wheel turn and a finger
    swipe each move the page, and it stays where they left it (the press hold once let go only for a wheel or a finger, so PageDown,
    the arrows, Space and End were put back for a second after every press - with a button focused, which is every press)."""
    fails = []
    for w, h, mob in [(1440, 900, False), (390, 844, True)]:
        moves = ['PageDown', 'ArrowDown', 'End', 'wheel'] if not mob else ['swipe', 'PageDown']
        for press in ['song', 'album']:
            for how in moves:
                p = Page(br, url, w, h, mob=mob)
                try:
                    p.go(); p.js("openSection('music')"); p.pg.wait_for_timeout(900)
                    p.press('#music .rel-card:nth-of-type(2) .rel-tl-toggle', 2500)
                    p.press('#music .rel-card.tracks-open .rel-track' if press == 'song' else '#music .rel-card:nth-of-type(3) .rel-tl-toggle', 60)
                    y0 = p.js('scrollY')
                    if how == 'wheel': p.pg.mouse.move(w / 2, h / 2); p.pg.mouse.wheel(0, 500)
                    elif how == 'swipe':
                        c = p.ctx.new_cdp_session(p.pg); x = w / 2   # (above the player bar: a swipe up on the bar opens the full player)
                        y = min(h * .6, p.js("(()=>{const b=document.getElementById('player-bar');const q=b&&b.getBoundingClientRect();return q&&q.height?q.top-20:innerHeight})()"))
                        c.send('Input.dispatchTouchEvent', {'type': 'touchStart', 'touchPoints': [{'x': x, 'y': y}]})
                        for i in range(1, 11): c.send('Input.dispatchTouchEvent', {'type': 'touchMove', 'touchPoints': [{'x': x, 'y': y - i * 35}]}); p.pg.wait_for_timeout(16)
                        c.send('Input.dispatchTouchEvent', {'type': 'touchEnd', 'touchPoints': []})
                    else:
                        for i in range(3 if how == 'ArrowDown' else 1): p.pg.keyboard.press(how); p.pg.wait_for_timeout(40)
                    p.pg.wait_for_timeout(2200); y1 = p.js('scrollY')
                    if y1 - y0 < 60: fails.append(f'{w}x{h} after a press on {"a song" if press == "song" else "an album"}: {how} undone or ignored (page {y0} -> {y1})')
                    fails += [f'{w}x{h} {press} {how}: {e}' for e in p.errs]
                except Exception as e: fails.append(f'{w}x{h} {press} {how}: crashed: {str(e)[:160]}')
                finally: p.close()
    fails += home_lands(br, url)
    return fails


# (Home always lands at the very top - owner, 2026-12-22: "sometimes the home button/toolbar logo does not fully return to the very top. ensure this
# is considered a bug to aggressively fixed". Caught: within a second of opening an album, the press hold scrolled the page back under the album's
# button on every frame of the glide home, and a script's scroll mid-glide ends the glide: the page rested 553px down on a phone, 1206px on a computer.)
SETTLED = "() => new Promise(r => { let last = -1, same = 0, n = 0; const t = () => { const y = scrollY; same = y === last ? same + 1 : 0; last = y; if (same >= 20 || ++n > 400) r(y); else requestAnimationFrame(t); }; t(); })"
def home_lands(br, url):
    """Home (the toolbar's logo, and the Tools menu's Home on a phone) pressed like a visitor from every kind of moment - scrolled far down, at
    the page's end, straight after a wheel turn, 60/250/600ms after opening or shutting an album, a song, a section, pressed twice - always comes
    to rest at exactly 0. Phone, tablet, computer, and a slow phone (4x CPU)."""
    fails = []
    ALB, SONG, SEC = '#music .rel-card:nth-of-type(3) .rel-tl-toggle', '#music .rel-card.tracks-open .rel-track', '#videos .sec-toggle'
    def home(p):
        xy = p.js("(()=>{for(const s of ['.nav .nav-logo .nav-home','.nav .nav-logo']){const e=document.querySelector(s);const q=e&&e.getBoundingClientRect();if(q&&q.width>4&&q.height>4)return [q.x+Math.min(q.width,44)/2,q.y+q.height/2]}return null})()")
        (p.pg.touchscreen.tap if p.mob else p.pg.mouse.click)(*xy)
    def far(p, n=10):
        p.pg.mouse.move(p.w / 2, p.h / 2)
        for _ in range(n): p.pg.mouse.wheel(0, 800); p.pg.wait_for_timeout(30)
    def music(p): p.js("openSection('music')"); p.pg.wait_for_timeout(900)
    cases = [('scrolled far down', lambda p: (far(p), p.pg.wait_for_timeout(1500))),
             ('straight after a wheel turn', lambda p: far(p)),
             ('at the page end', lambda p: (far(p, 30), p.pg.wait_for_timeout(1500))),
             ('pressed twice', lambda p: (far(p), p.pg.wait_for_timeout(800), home(p), p.pg.wait_for_timeout(120)))]
    for g in (60, 250, 600):
        cases += [(f'{g}ms after opening an album', lambda p, g=g: (music(p), p.press(ALB, g))),
                  (f'{g}ms after shutting an album', lambda p, g=g: (music(p), p.press(ALB, 2500), p.press(ALB, g))),
                  (f'{g}ms after opening a section', lambda p, g=g: p.press(SEC, g))]
    cases += [('250ms after a song', lambda p: (music(p), p.press('#music .rel-card:nth-of-type(2) .rel-tl-toggle', 2500), p.press(SONG, 250)))]
    for w, h, mob, slow in [(1440, 900, False, False), (390, 844, True, False), (768, 1024, True, False), (390, 844, True, True)]:
        for name, prep in (cases if not slow else cases[:2] + cases[4:7]):
            p = Page(br, url, w, h, mob=mob, slow=slow)
            try:
                p.go()
                if slow: p.pg.wait_for_function("[...document.styleSheets].some(x => /styles\\.[0-9a-f]+\\.min\\.css/.test(x.href || ''))", timeout=60000); p.pg.wait_for_timeout(800)   # (the whole stylesheet in: before it, only the first screen is laid out)
                prep(p); y0 = p.js('scrollY'); home(p); y = p.js(SETTLED)
                if y != 0: fails.append(f'{w}x{h}{" slow" if slow else ""} Home {name}: came to rest at {y}px, not the top (from {round(y0)})')
                fails += [f'{w}x{h} Home {name}: {e}' for e in p.errs]
            except Exception as e: fails.append(f'{w}x{h} Home {name}: crashed: {str(e)[:160]}')
            finally: p.close()
        if mob and not slow and w < 768:   # (the Tools menu's Home, which presses the logo on the visitor's behalf)
            p = Page(br, url, w, h, mob=True)
            try:
                p.go(); music(p); p.press(ALB, 250); p.press('#nav-toggle', 700); y0 = p.js('scrollY')
                if not p.press('.k-menu-home', 0): fails.append(f'{w}x{h} menu Home: no Home in the Tools menu')
                else:
                    y = p.js(SETTLED)
                    if y != 0: fails.append(f'{w}x{h} menu Home after an album: came to rest at {y}px, not the top (from {round(y0)})')
            except Exception as e: fails.append(f'{w}x{h} menu Home: crashed: {str(e)[:160]}')
            finally: p.close()
    return fails


SHAPE = """(i) => { const c = document.querySelectorAll('#releases-grid > .rel-card')[i], bar = c.querySelector('.rel-tl-toggle').getBoundingClientRect(), o = {};
  c.querySelectorAll(':scope > .rel-avail, .rel-listen, .rel-listen *, .rel-btns, .rel-btns > *, .rel-btns > * > *').forEach((e, k) => { if (e.closest('svg') && e.tagName !== 'svg') return;
    const r = e.getBoundingClientRect(); if (r.width) o[k + ' ' + String(e.className.baseVal ?? e.className).split(' ')[0]] = [r.left - bar.left, r.top - bar.top, r.width, r.height]; });
  return {bar: [bar.left, bar.top, bar.width, bar.height], parts: o}; }"""
# every album's streaming buttons: each name in its own box, and the logos and the names' boxes level along the row (owner, 2026-12-05: "align the content
# of these bubbles perfectly")
LEVEL = """() => { const bad = []; document.querySelectorAll('#releases-grid > .rel-card').forEach((c, i) => c.querySelectorAll('.rel-stores').forEach(g => {
  const ts = [...g.children].filter(t => t.getClientRects().length), at = (e, t) => e ? e.getBoundingClientRect().top + e.getBoundingClientRect().height / 2 - t.getBoundingClientRect().top : null;
  ts.forEach(t => { if (!t.querySelector(':scope > .st-w')) bad.push(`album ${i + 1}: "${t.textContent.trim()}" has no name box (never aligned)`); });
  const rows = {}; ts.forEach(t => { const k = Math.round(t.getBoundingClientRect().top); (rows[k] = rows[k] || []).push(t); });
  Object.values(rows).forEach(r => [['logos', '.pt'], ['names', ':scope > .st-w']].forEach(([what, sel]) => { const y = r.map(t => at(t.querySelector(sel), t));
    if (y.every(v => v !== null) && Math.max(...y) - Math.min(...y) > .05) bad.push(`album ${i + 1}: ${what} not level ${y.map(v => v.toFixed(2)).join(' ')}`); })); })); return bad; }"""


def check_shift(br, url):
    """Nothing shifts that is not meant to (owner, 2026-12-20, iPhone screenshots of an album open and shut: "notice what shifts"). The pressed control -
    an album's bar, a section's, a song's Lyrics, the press kit's - stays exactly where it was on screen as it opens and as it shuts; on a phone an
    album's Listen-on row and buttons keep their place and size against the bar; an album that stays shut never changes while another opens; and an
    album opened and shut again is exactly as it was; every album's streaming logos and names stand level along their row. (Caught: the streaming note restyled for a place it no longer sat in, 4px; every grey card copying
    the tile width of an opened album; a 171.6px cover and 18.225px lines grown by a fraction of a pixel the page could not scroll by; buttons centred on
    half pixels; an album measured for its fold before its Listen-on card took its shut shape, 30px; and on a phone names given 2.3em for two 15px lines,
    so a two-line name's logo stood 0.63px above a one-line name's.)"""
    fails, E = [], .05
    far = lambda a, b: any(abs(x - y) > E for x, y in zip(a, b))
    PAGE_H = "()=>document.documentElement.scrollHeight"
    POS = "(s)=>{const b=document.querySelector(s);if(!b)return null;const r=b.getBoundingClientRect();return [r.left,r.top,r.width,r.height]}"
    for w, h in [(320, 568), (360, 740), (390, 844), (600, 900), (768, 1024), (1024, 768), (1280, 800), (1440, 900), (2560, 1440)]:
        p = Page(br, url, w, h)
        try:
            p.go(); p.js("openSection('music')"); p.pg.wait_for_timeout(1200)
            fails += [f'{w}x{h}: {b}' for b in p.js(LEVEL)]
            n = p.js("document.querySelectorAll('#releases-grid > .rel-card').length")
            for i in range(n):
                sel = f'#music .rel-card:nth-of-type({i + 1}) .rel-tl-toggle'
                p.scroll_to(sel); p.pg.wait_for_timeout(700)
                a = p.js(SHAPE, i); others = {j: p.js(SHAPE, j)['parts'] for j in range(n) if j != i}
                p.press(sel, 3200); b = p.js(SHAPE, i)
                fails += [f'{w}x{h} album {i + 1} open: {x}' for x in p.js(LEVEL)]
                if far(a['bar'], b['bar']): fails.append(f'{w}x{h} album {i + 1} opened: its bar moved {[round(y - x, 2) for x, y in zip(a["bar"], b["bar"])]}')
                tiles = [k for k in a['parts'] if k.endswith(' rel-btn') and k in b['parts'] and (abs(a['parts'][k][2] - b['parts'][k][2]) > E or abs(a['parts'][k][3] - b['parts'][k][3]) > E)]
                if tiles: fails.append(f'{w}x{h} album {i + 1} opened: its streaming buttons changed size {[round(x, 1) for x in a["parts"][tiles[0]][2:]]} -> {[round(x, 1) for x in b["parts"][tiles[0]][2:]]} (owner, 2026-12-20: the cover gives way, not the buttons)')
                if w <= 600:
                    moved = [k for k in a['parts'] if k in b['parts'] and far(a['parts'][k], b['parts'][k])]
                    if moved: fails.append(f'{w}x{h} album {i + 1} opened: {moved[0]} shifted against the bar {[round(y - x, 2) for x, y in zip(a["parts"][moved[0]], b["parts"][moved[0]])]}' + (f' (+{len(moved) - 1} more)' if len(moved) > 1 else ''))
                for j, before in others.items():
                    now = p.js(SHAPE, j)['parts']; ch = [k for k in before if k in now and (abs(before[k][2] - now[k][2]) > E or abs(before[k][3] - now[k][3]) > E)]
                    if ch: fails.append(f'{w}x{h} album {i + 1} opened: shut album {j + 1} changed: {ch[0]} {[round(x, 1) for x in before[ch[0]][2:]]} -> {[round(x, 1) for x in now[ch[0]][2:]]}')
                if i + 1 < n:   # (from one open album straight to the next)
                    nx = f'#music .rel-card:nth-of-type({i + 2}) .rel-tl-toggle'; p.scroll_to(nx); p.pg.wait_for_timeout(700)
                    q0 = p.js(POS, nx); p.press(nx, 3200); q1 = p.js(POS, nx)
                    if far(q0, q1): fails.append(f'{w}x{h} album {i + 2} opened with album {i + 1} open: its bar moved {round(q1[1] - q0[1], 2)}px')
                    p.press(nx, 3200); p.press(sel, 3200)
                s0 = p.js(SHAPE, i); p.press(sel, 3200); c = p.js(SHAPE, i)
                if far(s0['bar'], c['bar']): fails.append(f'{w}x{h} album {i + 1} shut: its bar moved {[round(y - x, 2) for x, y in zip(s0["bar"], c["bar"])]}')
                left = [k for k in a['parts'] if k in c['parts'] and far(a['parts'][k], c['parts'][k])]
                if left: fails.append(f'{w}x{h} album {i + 1} opened and shut: not as it was: {left[0]} {[round(y - x, 2) for x, y in zip(a["parts"][left[0]], c["parts"][left[0]])]}')
                fails += [f'{w}x{h} album {i + 1} opened and shut: {b}' for b in p.js(LEVEL)]
            for sel, setup in [('#contact .sec-toggle', None), ('#videos .sec-toggle', None), ('#music .sec-toggle', None), ('#epk button.epk-show', None),
                               ('#music .rel-card.tracks-open .rel-track-wrap button.rel-lyrics-toggle', '#music .rel-card:nth-of-type(2) .rel-tl-toggle')]:
                if setup: p.js("openSection('music')"); p.pg.wait_for_timeout(900); p.press(setup, 3200)
                for step in ('first press', 'second press'):
                    if not p.scroll_to(sel): fails.append(f'{w}x{h}: {sel} not found'); break
                    p.pg.wait_for_timeout(700); q0 = p.js(POS, sel); h0 = p.js(PAGE_H); p.press(sel, 3200); q1 = p.js(POS, sel)
                    # (owner, 2026-12-28, "Let the button slide": a section shut with the page's end on screen goes down with the page as it shortens -
                    # the footer never leaves the bottom, 2026-12-04 - and ends with the page at its very end; it never moves sideways, up, or changes size)
                    if q1 and step == 'second press' and p.js(PAGE_H) < h0 and p.js("()=>scrollY+innerHeight>=document.documentElement.scrollHeight-2") and q1[1] > q0[1] and not far(q0[:1] + q0[2:], q1[:1] + q1[2:]): continue
                    if q1 and far(q0, q1): fails.append(f'{w}x{h} {sel.split(" ")[0]} {sel.split(".")[-1]} {step}: it moved {round(q1[1] - q0[1], 2)}px')
            fails += [f'{w}x{h}: {e}' for e in p.errs + p.js(STATE)]
        except Exception as e: fails.append(f'{w}x{h}: crashed: {str(e)[:160]}')
        finally: p.close()
    # (a song's lyrics open keep the rows' rhythm: the box starts as far under the song's buttons as a shut row's foot, and the next song starts as far
    # below the box as below a shut row - owner, 2026-12-21, "i noticed the row spacing changed": the box touched the buttons and 18px more was left under it)
    RHY = """(i) => { const ws = [...document.querySelectorAll('#music .rel-card.tracks-open .rel-track-wrap')], w = ws[i], R = e => e.getBoundingClientRect(), B = x => [...x.querySelectorAll(':scope > .rel-track, :scope > .rel-lyrics-toggle')];
      const bb = Math.max(...B(w).map(e => R(e).bottom)), nt = Math.min(...B(ws[i + 1]).map(e => R(e).top)), I = w.querySelector('.rel-lyrics-inner'), open = w.querySelector('button.rel-lyrics-toggle.open');
      return open ? [+(R(I).top - bb).toFixed(2), +(nt - R(I).bottom).toFixed(2)] : [+(R(w).bottom - bb).toFixed(2), +(nt - bb).toFixed(2)]; }"""
    for w, h in [(390, 844), (1440, 900), (2560, 1440)]:
        p = Page(br, url, w, h)
        try:
            p.go(); p.js("openSection('music')"); p.pg.wait_for_timeout(800); p.press('#music .rel-card:nth-of-type(1) .rel-tl-toggle', 2500)
            for i in (0, 3):
                shut = p.js(RHY, i); sel = f'#music .rel-card.tracks-open .rel-track-wrap:nth-of-type({i + 1}) button.rel-lyrics-toggle'
                p.press(sel, 2500); op = p.js(RHY, i)
                if any(abs(a - b) > .05 for a, b in zip(shut, op)): fails.append(f'{w}x{h} song {i + 1} lyrics open: under its buttons/before the next song {op}px, shut {shut}px')
                p.press(sel, 2500)
            fails += [f'{w}x{h}: {e}' for e in p.errs]
        except Exception as e: fails.append(f'{w}x{h} lyrics rhythm: crashed: {str(e)[:160]}')
        finally: p.close()
    # (the strip under the hero photo is the same on every load: measured on a frame of the hero's wobble, a reading 0.00006px out put its edge
    # a 64th of a pixel out on one load in a few)
    STRIP = "(() => { const L = document.querySelector('#latest .hero-split-left'); return L ? ['--strip-top', '--strip-H'].map(k => L.style.getPropertyValue(k)) : null; })()"
    for w, h in [(390, 844), (1100, 800), (1920, 1080)]:
        strips = set()
        for k in range(4):
            p = Page(br, url, w, h)
            try:
                p.go(wait=2500)
                for t in range(2):
                    st = p.js(STRIP); st = tuple(st) if st else None; strips.add(st)
                    if st and any(abs(float(v[:-2]) * 64 - round(float(v[:-2]) * 64)) > 1e-6 for v in st if v): fails.append(f'{w}x{h}: the hero strip is off the 64ths of a pixel the page is laid out on: {st}')
                    p.pg.wait_for_timeout(1700)
                fails += [f'{w}x{h}: {e}' for e in p.errs]
            except Exception as e: fails.append(f'{w}x{h} hero strip: crashed: {str(e)[:160]}')
            finally: p.close()
        if len(strips) > 1: fails.append(f'{w}x{h}: the hero strip differs from one load or moment to the next: {sorted(map(str, strips))}')
    # (a toggle that changes its word changes its colour as one fade, from the old face to the new: the page wrote the new colour back onto the button
    # under the fading-in face, two see-through colours read brighter than either, and the colour snapped darker as the fade ended - owner, 2026-12-21,
    # "stuff still shifts around a tad and changes color")
    MORPH = """(sel) => { const b = document.querySelector(sel), bad = [], t0 = performance.now(); let last = null, seen = false;
      window.__morph = new Promise(res => { const f = () => { const cs = getComputedStyle(b), w = b.querySelector(':scope > .btn-was');
        if (w) { seen = true; if (cs.backgroundImage !== 'none') bad.push('its own colour painted under the fade: ' + cs.backgroundImage.slice(0, 60));
          const ln = b.querySelector(':scope > .btn-face > :first-child'); if (ln) last = getComputedStyle(ln).backgroundImage; }
        else if (seen) { if (last && cs.backgroundImage !== last) bad.push('its colour snapped as the fade ended: ' + last.slice(0, 60) + ' -> ' + cs.backgroundImage.slice(0, 60)); return res([...new Set(bad)]); }
        if (performance.now() - t0 < 3000) requestAnimationFrame(f); else res(seen ? bad : ['no colour fade seen']); }; requestAnimationFrame(f); }); }"""
    for w, h in [(390, 844), (1440, 900)]:
        p = Page(br, url, w, h)
        try:
            p.go(); p.js("openSection('music')"); p.pg.wait_for_timeout(1000)
            for sel in ['#music .rel-card:nth-of-type(2) .rel-tl-toggle', '#music .rel-card:nth-of-type(2) .rel-tl-toggle', '#videos .sec-toggle', '#videos .sec-toggle', '#epk button.epk-show', '#epk button.epk-show']:
                if not p.scroll_to(sel): fails.append(f'{w}x{h}: {sel} not found'); continue
                p.pg.wait_for_timeout(500); p.js(MORPH, sel); p.press(sel, 100)
                fails += [f'{w}x{h} {sel.split(" ")[0]} {sel.split(".")[-1]}: {b}' for b in p.pg.evaluate('() => window.__morph')]
                p.pg.wait_for_timeout(2500)
            fails += [f'{w}x{h}: {e}' for e in p.errs]
        except Exception as e: fails.append(f'{w}x{h} colour fades: crashed: {str(e)[:160]}')
        finally: p.close()
    # (an album open while the window is resized ends exactly as one opened at the new size: copied from whichever album was shut, the sizes of an
    # open album's cover and of the grey cards' buttons had nothing to copy once the only live album was open - 166px cover, 122.5px buttons -
    # and its details kept an even height worked out for the old width, 0.6-0.9px off)
    CARDS = """() => [...document.querySelectorAll('#releases-grid > .rel-card')].map(c => { const q = c.getBoundingClientRect(), o = {card: [q.width, q.height]};
      c.querySelectorAll(':scope > *, .rel-listen, .rel-stores > a, .rel-btns > *, .rel-info > *').forEach((e, k) => { const r = e.getBoundingClientRect(); if (r.width) o[k + ' ' + String(e.className.baseVal ?? e.className).split(' ')[0]] = [r.left - q.left, r.top - q.top, r.width, r.height]; }); return o; })"""
    for (w0, h0), (w1, h1), lyr in [((390, 844), (1440, 900), 0), ((1440, 900), (390, 844), 0), ((2560, 1440), (1280, 800), 0), ((700, 900), (1000, 900), 0), ((390, 844), (1440, 900), 1), ((1100, 800), (2560, 1440), 1)]:
        got = []
        for start in ((w0, h0), (w1, h1)):
            p = Page(br, url, *start, mob=False)
            try:
                p.go(); p.js("openSection('music')"); p.pg.wait_for_timeout(1000); p.press('#music .rel-card:nth-of-type(2) .rel-tl-toggle', 3000)
                if lyr: p.press('#music .rel-card.tracks-open .rel-track-wrap:nth-of-type(2) button.rel-lyrics-toggle', 3000)
                if start != (w1, h1): p.pg.set_viewport_size({'width': w1, 'height': h1}); p.pg.wait_for_timeout(2500)
                got.append(p.js(CARDS)); fails += [f'{w0}->{w1}: {e}' for e in p.errs]
            except Exception as e: fails.append(f'{w0}->{w1}: crashed: {str(e)[:160]}')
            finally: p.close()
        if len(got) == 2:
            for j, (a, b) in enumerate(zip(*got)):
                d = [k for k in b if k not in a or far(a[k], b[k])]
                if d: fails.append(f'album 2 open{" with lyrics" if lyr else ""}, window {w0}x{h0} -> {w1}x{h1}: album {j + 1} not as at a fresh {w1}px: {d[0]} {[round(x, 1) for x in a.get(d[0], [])]} vs {[round(x, 1) for x in b[d[0]]]}' + (f' (+{len(d) - 1} more)' if len(d) > 1 else ''))
    # (with motion reduced or Effects off an album and a song's lyrics open to exactly the shape the glides end on: opened without a glide, an album's
    # details kept an even height worked out before they had settled, 0.3px off on wide screens)
    for w, h in [(390, 844), (1440, 900), (2560, 1440)]:
        got = {}
        for mode in ('glide', 'reduced', 'calm'):
            p = Page(br, url, w, h)
            try:
                if mode == 'reduced': p.pg.emulate_media(reduced_motion='reduce')
                p.go()
                if mode == 'calm': p.js("document.documentElement.classList.add('psy-calm')"); p.pg.wait_for_timeout(300)
                p.js("openSection('music')"); p.pg.wait_for_timeout(900); p.press('#music .rel-card:nth-of-type(2) .rel-tl-toggle', 2600); a = p.js(CARDS)
                p.press('#music .rel-card.tracks-open .rel-track-wrap:nth-of-type(2) button.rel-lyrics-toggle', 2600); got[mode] = (a, p.js(CARDS))
                fails += [f'{w}x{h} {mode}: {e}' for e in p.errs + p.js(STATE)]
            except Exception as e: fails.append(f'{w}x{h} {mode}: crashed: {str(e)[:160]}')
            finally: p.close()
        for mode in ('reduced', 'calm'):
            for what, k in (('album', 0), ('lyrics', 1)):
                if 'glide' not in got or mode not in got: continue
                for j, (x, y) in enumerate(zip(got['glide'][k], got[mode][k])):
                    d = [q for q in y if q not in x or far(x[q], y[q])]
                    if d: fails.append(f'{w}x{h} {what} opened with {mode} motion: album {j + 1} not as the glide leaves it: {d[0]} {[round(v, 1) for v in x.get(d[0], [])]} vs {[round(v, 1) for v in y[d[0]]]}')
    return fails


def dead_functions():
    """No function in the page's source that nothing calls (2026-12-24: five were found - a menu toggle, a track label, the
    press kit's old file list, a PDF footer title and a JPEG encoder - kept and shipped for nothing)."""
    src = open(os.path.join(ROOT, 'index-src.html'), encoding='utf-8').read()
    return [f'index-src.html: function {n}() is never called' for n in sorted(set(re.findall(r'\bfunction\s+([A-Za-z_$][\w$]*)\s*\(', src)))
            if len(re.findall(r'(?<![\w$.])' + re.escape(n) + r'(?![\w$])', src)) < 2]


def seo_signals():
    """What every page says the site is, read from the published files as a crawler or an AI reads them: the one sentence in
    build_lyrics_pages.CORE (quoted in CLAUDE.md) word for word in the home page's description, social tags and schema, and in
    About, llms.txt and the README; no page describing the artist another way ('outsider', dropped by the owner 2026-12-23);
    every JSON-LD block parses; one <title> a page, and every indexed page has its own title, a description, one <h1> and a
    canonical on https://ashstu.art; the sitemap lists exactly the indexed pages; robots.txt lets everyone in and names it."""
    import subprocess, html as H, xml.etree.ElementTree as ET
    sys.path.insert(0, os.path.join(ROOT, 'scripts')); from build_lyrics_pages import CORE
    SITE = 'https://ashstu.art/'; fails = []
    rd = lambda f: open(os.path.join(ROOT, f), encoding='utf-8', errors='replace').read()
    files = [f for f in subprocess.run(['git', '-C', ROOT, 'ls-files', '-co', '--exclude-standard', '*.html'], capture_output=True, text=True).stdout.split()
             if not f.startswith(('shared/', 'node_modules/')) and f != 'index-src.html' and not re.match(r'google\w+\.html$', f)]
    def att(t, a):
        m = re.search(r'\b' + a + r'\s*=\s*"([^"]*)"', t); return H.unescape(m.group(1)) if m else None
    def walk(o):
        if isinstance(o, dict):
            yield o
            for v in o.values(): yield from walk(v)
        elif isinstance(o, list):
            for v in o: yield from walk(v)
    info, titles, descs = {}, {}, {}
    for f in files:
        raw = rd(f); s = re.sub(r'<!--.*?-->|<template\b.*?</template>', '', raw, flags=re.S)
        head = s.split('</head>')[0]
        meta = {}
        for t in re.findall(r'<meta\b[^>]*>', head):
            k = att(t, 'name') or att(t, 'property')
            if k: meta.setdefault(k, []).append(att(t, 'content') or '')
        lds = []
        for b in re.findall(r'<script type="application/ld\+json">(.*?)</script>', s, re.S):
            try: lds.append(json.loads(b))
            except ValueError as e: fails.append(f'{f}: JSON-LD does not parse ({str(e)[:60]})')
        body = re.sub(r'<script\b.*?</script>|<style\b.*?</style>', '', s, flags=re.S)
        canon = [att(t, 'href') for t in re.findall(r'<link\b[^>]*\brel="canonical"[^>]*>', head)]
        redirect = 'http-equiv="refresh"' in head
        noindex = any('noindex' in v for v in meta.get('robots', []))
        nt = len(re.findall(r'<title\b', head))
        if nt != 1: fails.append(f'{f}: {nt} <title> tags')
        title = H.unescape(re.sub(r'<[^>]+>', '', (re.findall(r'<title\b[^>]*>(.*?)</title>', head, re.S) or [''])[0])).strip()
        said = [title] + [v for k in ('description', 'og:description', 'twitter:description', 'og:title', 'og:image:alt', 'twitter:image:alt') for v in meta.get(k, [])]
        said += re.findall(r'<h1\b[^>]*>(.*?)</h1>', body, re.S) + re.findall(r'<h1\b[^>]*aria-label="([^"]*)"', body)
        for o in (n for ld in lds for n in walk(ld)):
            said += [str(o.get('description', '')), json.dumps(o.get('keywords', ''))]
            if str(o.get('@id', '')).endswith('/#artist'):
                said.append(json.dumps(o.get('genre', '')))
                if 'description' in o and o['description'] != CORE: fails.append(f'{f}: the artist schema describes ash stu otherwise: {o["description"][:80]}')
                if len(o) > 1 and not (o.get('image') and o.get('sameAs')): fails.append(f'{f}: the artist schema lacks his photo or official profiles')   # (owner, 2026-12-24: every AI answer shows who he is)
                if 'alternateName' in o and o['alternateName'] not in (['Ashton Stubblefield'], 'Ashton Stubblefield'): fails.append(f'{f}: the artist schema names ash stu otherwise: {o["alternateName"]}')   # (owner, 2026-12-24: only the former name)
        if any('outsider' in x.lower() for x in said): fails.append(f'{f}: describes ash stu as "outsider" (title, tags, h1 or schema)')
        info[f] = dict(meta=meta, lds=lds, canon=canon)
        if redirect or noindex:
            if redirect and not canon: fails.append(f'{f}: a redirect with no canonical')
            continue
        if len(canon) != 1 or not canon[0].startswith(SITE): fails.append(f'{f}: canonical {canon}'); continue
        if f != '404.html' and canon[0] != SITE + f[:-len('index.html')]: fails.append(f'{f}: canonical {canon[0]} is not its own address')
        if meta.get('og:url') and meta['og:url'][0] != canon[0]: fails.append(f'{f}: og:url {meta["og:url"][0]} differs from its canonical')
        d = (meta.get('description') or [''])[0].strip()
        if not d: fails.append(f'{f}: no meta description')
        nh = len(re.findall(r'<h1\b', body))
        if nh != 1: fails.append(f'{f}: {nh} <h1> headings')
        if title in titles: fails.append(f'{f}: the same <title> as {titles[title]}')
        if d and d in descs: fails.append(f'{f}: the same description as {descs[d]}')
        titles[title] = f; descs[d] = f
        info[f]['indexed'] = canon[0]
    home = info.get('index.html')
    if not home: return fails + ['index.html missing']
    for k in ('description', 'og:description', 'twitter:description'):
        if CORE not in (home['meta'].get(k) or [''])[0]: fails.append(f'home {k} lacks the core sentence')
    nodes = {str(o.get('@id', '')): o for ld in home['lds'] for o in walk(ld) if isinstance(o, dict) and len(o) > 1}   # (the full entries, not the bare {"@id"} references to them)
    if nodes.get(SITE + '#artist', {}).get('description') != CORE: fails.append('home artist schema description is not the core sentence')
    if CORE not in nodes.get(SITE + '#website', {}).get('description', ''): fails.append('home WebSite schema description lacks the core sentence')
    if (info.get('about/index.html', {}).get('meta', {}).get('description') or [''])[0] != CORE: fails.append('About description is not the core sentence')
    for f in ('llms.txt', 'README.md', 'CLAUDE.md'):
        t = rd(f)
        if CORE not in t: fails.append(f'{f}: lacks the core sentence')
        if f != 'CLAUDE.md' and 'outsider' in t.lower(): fails.append(f'{f}: says "outsider"')
    _w = rd('llms.txt').split('## Who is ash stu', 1)
    if len(_w) < 2 or CORE not in _w[1][:400] or 'Official site: https://ashstu.art/' not in _w[1] or '### Releases' not in _w[1] or '### Official profiles' not in _w[1]:
        fails.append('llms.txt: the "Who is ash stu" facts (sentence, official site, releases, profiles) are missing')
    try:
        locs = [e.text.strip() for e in ET.fromstring(rd('sitemap.xml').encode()).iter('{http://www.sitemaps.org/schemas/sitemap/0.9}loc')]
    except ET.ParseError as e: return fails + [f'sitemap.xml does not parse: {e}']
    if len(set(locs)) != len(locs): fails.append('sitemap.xml lists a page twice')
    indexed = {v['indexed'] for k, v in info.items() if v.get('indexed') and k != '404.html'}
    fails += [f'sitemap.xml lists {u}, not an indexed page' for u in sorted(set(locs) - indexed)]
    fails += [f'{u} is indexed but missing from sitemap.xml' for u in sorted(indexed - set(locs))]
    rb = rd('robots.txt')
    if 'Sitemap: ' + SITE + 'sitemap.xml' not in rb: fails.append('robots.txt does not name the sitemap')
    if re.search(r'(?mi)^Disallow:\s*/\s*$', rb): fails.append('robots.txt shuts crawlers out')
    return fails


def check_pages(br, url):
    """Every published page at the narrowest and widest windows: no error, no failed fetch, no sideways scroll, every picture has alt text,
    every button has a name."""
    import subprocess
    fails = seo_signals() + dead_functions()
    pages = sorted(f[:-len('index.html')] for f in subprocess.run(['git', '-C', ROOT, 'ls-files', '-co', '--exclude-standard', '*index.html'], capture_output=True, text=True).stdout.split()
                   if not f.startswith(('shared/', 'node_modules/')))
    axe_file = os.path.join(ROOT, 'node_modules', 'axe-core', 'axe.min.js')
    if not os.path.exists(axe_file): return ['axe-core is not installed: run npm install']
    axe = open(axe_file).read()
    for w, h in [(320, 568), (2560, 1440)]:
        p = Page(br, url, w, h)
        try:
            for path in pages:
                p.pg.goto('about:blank'); p.pg.wait_for_timeout(50); p.errs.clear()   # (fetches the last page had in flight end with it: not this page's)
                try:
                    p.pg.goto(url + path, wait_until='load', timeout=60000); p.pg.wait_for_timeout(900)
                    r = p.js("""() => ({sw: document.documentElement.scrollWidth, noalt: [...document.images].filter(i => !i.hasAttribute('alt')).map(i => i.src.slice(-40)),
                        noname: [...document.querySelectorAll('button, [role=button]')].filter(b => b.getClientRects().length && !b.closest('[aria-hidden=true]') && !(b.getAttribute('aria-label') || b.getAttribute('aria-labelledby') || b.title || b.textContent.trim())).map(b => b.outerHTML.slice(0, 60))})""")
                    p.js("document.querySelectorAll('img[loading=lazy]').forEach(i => i.loading = 'eager')"); p.pg.wait_for_timeout(300)
                    bad = p.errs[:] + p.js(CREDIT_CLEAR) + ([f'sideways scroll {r["sw"]}'] if r['sw'] > w + 1 else []) + [f'picture without alt: {x}' for x in r['noalt'][:2]] + [f'button without a name: {x}' for x in r['noname'][:2]]
                    p.pg.wait_for_function("!document.documentElement.classList.contains('deep-landing')", timeout=4000)   # (a page landing on an album or song is unseen by everyone, readers included, for up to 2.5s)
                    p.pg.add_script_tag(content=axe)
                    bad += p.pg.evaluate("async () => (await axe.run(document, {resultTypes: ['violations']})).violations.map(v => v.id + ': ' + v.nodes.slice(0, 2).map(n => n.target.join(' ')).join(' | '))")
                    fails += [f'{w}x{h} /{path}: {e}' for e in bad]
                except Exception as e: fails.append(f'{w}x{h} /{path}: crashed: {str(e)[:160]}')
        finally: p.close()
    # (and in the press kit's photo viewer, every photo in turn)
    for w, h in [(390, 844), (1440, 900)]:
        p = Page(br, url, w, h)
        try:
            p.go(); p.js("openSection('epk')"); p.pg.wait_for_timeout(1200)
            n = p.js("document.querySelectorAll('#epk .epk-shot img').length")
            for k in range(n):
                if not p.js(f"(() => {{ const b = document.querySelectorAll('#epk .epk-shot img')[{k}].closest('a,button'); if (!b) return false; b.click(); return true; }})()"): continue
                p.pg.wait_for_timeout(1000); fails += [f'{w}x{h} photo viewer {k + 1}: {e}' for e in p.js(CREDIT_CLEAR)]
                p.pg.keyboard.press('Escape'); p.pg.wait_for_timeout(700)
            # (owner, 2026-12-29: "In full screen the painting shouldn't have rounded corner, and there should be no header as the title is already below")
            p.js("openSection('music')"); p.pg.wait_for_timeout(1500); p.js("document.querySelector('#music .rel-tl-toggle').click()"); p.pg.wait_for_timeout(2600)   # (the painting is behind View on its line in its song's row in My Anima: owner, 2026-12-31)
            p.js("document.querySelector('.song-art-view').click()"); p.pg.wait_for_timeout(1200)
            fails += [f'{w}x{h} painting full screen: {e}' for e in p.js(PAINTING_PLAIN)]
            # (owner, 2026-12-29: "when looking at the painting in fullscreen verticle, then rotating, the fullscreen's scaling and stuff gets broken" -
            # a turned phone gives the viewer its new box after the window's resize event: the box changes here with no such event at all)
            p.js(PAINTING_TURN_SET); p.pg.wait_for_timeout(600)
            fails += [f'{w}x{h} painting full screen, its box changed with no resize event: {e}' for e in p.js(PAINTING_TURN)]
            p.pg.keyboard.press('Escape'); p.pg.wait_for_timeout(700)
            fails += [f'{w}x{h} photo viewer: {e}' for e in p.errs]
        except Exception as e: fails.append(f'{w}x{h} photo viewer: crashed: {str(e)[:160]}')
        finally: p.close()
    # (a page opened at an album or a song is shown 2.5s at most from the tap, not from when its stylesheet came in - a phone on a slow line saw
    # nothing for 5s - and the cover it lands on is the first picture on the line, ahead of the scripts and of the home photo it does not show)
    for path in ['albums/my-anima/', 'lyrics/vcr/']:
        p = Page(br, url, 390, 844)
        try:
            cdp = p.pg.context.new_cdp_session(p.pg); cdp.send('Emulation.setCPUThrottlingRate', {'rate': 4})
            p.pg.add_init_script("window.__dl=[];new MutationObserver(()=>{const on=document.documentElement.classList.contains('deep-landing');if(!window.__dl.length||window.__dl[window.__dl.length-1][0]!==on)window.__dl.push([on,performance.now()]);}).observe(document,{attributes:true,subtree:true,attributeFilter:['class']});")
            p.pg.goto(url + path, wait_until='load', timeout=90000); p.pg.wait_for_timeout(4000)
            dl = p.js("window.__dl"); res = p.js("performance.getEntriesByType('resource').map(r => [decodeURIComponent(r.name), r.startTime])")
            if dl and dl[-1][0]: fails.append(f'/{path}: still unseen 4s after loading')
            elif len(dl) >= 2 and dl[1][1] > max(dl[0][1], 2500) + 400: fails.append(f'/{path}: unseen until {dl[1][1]:.0f}ms (2.5s at most from the tap)')
            imgs = [r for r in sorted(res, key=lambda r: r[1]) if re.search(r'\.(webp|jpe?g|png|avif)', r[0])]
            main_at = min((r[1] for r in res if '/main.' in r[0]), default=1e9)
            if not imgs or '/Images/Releases/' not in imgs[0][0] or imgs[0][1] > main_at: fails.append(f'/{path}: the first picture fetched is not its cover, before the scripts: {imgs[:1]}')
            hero = [r for r in imgs if 'hero-ash-stu-guitar' in r[0]]
            if hero and hero[0][1] < imgs[0][1]: fails.append(f'/{path}: the unseen home photo was fetched before its cover')
            fails += [f'/{path}: {e}' for e in p.errs]
        except Exception as e: fails.append(f'/{path} landing: crashed: {str(e)[:160]}')
        finally: p.close()
    # (a video's own page opens its viewer: every button in the viewer's header is one 44px tile on one line, on every load - painted as a streaming
    # button after the header had shaped it, its YouTube button came out 60px tall with its name wrapped on one phone load in four)
    for k in range(8):
        w, h = [(390, 844), (1440, 900)][k % 2]
        p = Page(br, url, w, h)
        try:
            p.go('videos/vcr/', wait=3000)
            for b in p.js("[...document.querySelectorAll('dialog.mp > .mp-bar > .mp-actions > *, dialog.mp > .mp-bar > .mp-close')].filter(e => e.getClientRects().length).map(e => [e.id || e.className, e.getBoundingClientRect().height, getComputedStyle(e).whiteSpace])"):
                if abs(b[1] - 44) > .5 or b[2] != 'nowrap': fails.append(f'{w}x{h} /videos/vcr/ load {k + 1}: viewer button {b[0]} is {b[1]:.1f}px, {b[2]} (44px, one line)')
            fails += [f'{w}x{h} /videos/vcr/ load {k + 1}: {e}' for e in p.errs]
        except Exception as e: fails.append(f'{w}x{h} /videos/vcr/: crashed: {str(e)[:160]}')
        finally: p.close()
    return fails


CHECKS = {'errors': check_errors, 'layout': check_layout, 'hammer': check_hammer, 'network': check_network,
          'inputs': check_inputs, 'keys': check_keys, 'links': check_links, 'media': check_media, 'storage': check_storage,
          'failures': check_failures, 'flows': check_flows, 'bounce': check_bounce, 'shift': check_shift, 'scroll': check_scroll, 'pages': check_pages}

if __name__ == '__main__':
    from playwright.sync_api import sync_playwright
    want = [a for a in sys.argv[1:] if a in CHECKS] or list(CHECKS)
    httpd = None; url = os.environ.get('URL')
    if not url: httpd, url = serve()
    bad = 0
    with sync_playwright() as pw:
        br = pw.chromium.launch(executable_path='/usr/bin/google-chrome', args=GPU)
        for name in want:
            t = time.time(); f = CHECKS[name](br, url)
            print(f"{'PASS' if not f else 'FAIL'}  {name}  ({time.time() - t:.0f}s)", flush=True)
            for x in sorted(set(f))[:40]: print('      ' + x, flush=True)
            bad += bool(f)
        br.close()
    if httpd: httpd.shutdown()
    sys.exit(1 if bad else 0)
