#!/usr/bin/env python3
"""The look gate: proves a change left the site looking the same (or shows exactly what moved).

For every state below (home, each section, an open album, a playing song, lyrics, menus, the song/album/video pages) at
three window sizes, it records every rendered element's box and every computed style that differs from that tag's
browser default, ::before/::after included. `record` takes the baseline twice and remembers what differs between the
two runs on its own (stars, clocks, random flourishes) so that noise is never reported. `check` compares a new run with
the baseline and lists what changed, grouped by property.

  python3 scripts/visual_gate.py record /tmp/gate        (before a change; serves the repo itself on a spare port)
  python3 scripts/visual_gate.py check  /tmp/gate        (after rebuilding; exit 1 if anything moved)
  python3 scripts/visual_gate.py rescore /tmp/gate       (score the last check again, without a browser)
  ONLY=desk:music,phone:album0 ...                       (a subset while working)
  GLIDE=chip ...                                          (with the graphics-chip glides on trial)

Output never goes in the repo (GitHub Pages publishes every tracked file).
"""
import gzip, http.server, json, os, re, socketserver, sys, threading, functools
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GPU = ['--disable-renderer-backgrounding', '--disable-background-timer-throttling', '--enable-gpu', '--ignore-gpu-blocklist',
       '--use-angle=vulkan', '--enable-features=Vulkan', '--autoplay-policy=no-user-gesture-required']
MOUSE = '--blink-settings=primaryHoverType=2,availableHoverTypes=2,primaryPointerType=4,availablePointerTypes=4'
SIZES = {
    'phone': dict(viewport={'width': 390, 'height': 844}, device_scale_factor=3, is_mobile=True, has_touch=True),
    'mid':   dict(viewport={'width': 1100, 'height': 700}, device_scale_factor=1),
    'desk':  dict(viewport={'width': 1920, 'height': 925}, device_scale_factor=1),
}
WAIT_IDLE = """() => new Promise(r => { let n = 0; const t = () => { if ((window._glidesOn || 0) > 0 || document.querySelector('.fold-now')) n = 0; else n++;
  if (n > 6) r(); else setTimeout(t, 100) }; t() })"""
OPEN_ALBUM = "i => document.querySelectorAll('#music .rel-tl-toggle')[i].click()"
# a state = (name, url path, [steps]); a step is ('js', code[, arg]) or ('wait', ms) or ('idle',)
STATES = [
    ('home', '/', []),
    ('footer', '/', [('js', 'scrollTo(0, document.documentElement.scrollHeight)'), ('wait', 600)]),
    ('music', '/', [('js', "openSection('music')"), ('idle',)]),
    ('album0', '/', [('js', "openSection('music')"), ('idle',), ('js', OPEN_ALBUM, 0), ('idle',)]),
    ('album1', '/', [('js', "openSection('music')"), ('idle',), ('js', OPEN_ALBUM, 1), ('idle',)]),
    ('playing', '/', [('js', "openSection('music')"), ('idle',), ('js', OPEN_ALBUM, 1), ('idle',),
                      ('js', "document.querySelectorAll('#music .rel-card')[1].querySelectorAll('.rel-track .rel-track-word')[1].click()"), ('wait', 1500),
                      ('js', "document.querySelectorAll('audio').forEach(a => { a.pause(); a.currentTime = 0 })"), ('wait', 600)]),
    ('lyrics', '/', [('js', "openSection('music')"), ('idle',), ('js', OPEN_ALBUM, 1), ('idle',),
                     ('js', "document.querySelectorAll('#music .rel-card')[1].querySelector('.rel-lyrics-toggle').click()"), ('wait', 1500), ('idle',)]),
    ('videos', '/', [('js', "openSection('videos')"), ('idle',)]),
    ('contact', '/', [('js', "openSection('contact')"), ('idle',)]),
    ('epk', '/', [('js', "openSection('epk')"), ('idle',)]),
    ('listen', '/', [('js', "document.querySelector('.nav-listen-btn').click()"), ('wait', 800)]),
    ('menu', '/', [('js', "(document.querySelector('.nav-toggle:not([hidden])') && document.querySelector('.nav-toggle').getBoundingClientRect().width ? document.querySelector('.nav-toggle') : document.querySelectorAll('.k-tool')[1]).click()"), ('wait', 800)]),
    ('song-page', '/lyrics/still-sad/', []),
    ('album-page', '/albums/my-anima/', []),
    ('video-page', '/videos/vcr/', []),
    ('privacy', '/privacy/', []),
]

# (the About quote moves on after 14 s on screen: a state reached a moment later showed the next quote, and the gate reported it as a change)
# (each function in the scripts draws its own seeded numbers, seeded from its own code with every name read as the same, so a build that leaves it alone draws the same however the minifier renames it: with one sequence shared, the stars and confetti drew a different number of them
# before the quotes were shuffled, and each run opened on another quote; and the clock held still, since the quote re-arms with the time it has left - the 14 s hold alone missed it; and the name's letters, which step
# to their next colours every 3 s, held on their first)
INIT = """(() => { const own = new WeakMap(), step = (s) => (s * 16807) % 2147483647; let shared = 1234567;
  Math.random = function rnd() { const f = rnd.caller; let s;
    if (f) { s = own.has(f) ? own.get(f) : [...String(f).replace(/[A-Za-z_$][\\w$]*/g, 'x')].reduce((h, c) => (h * 31 + c.charCodeAt(0)) % 2147483647, 1234567) || 1; s = step(s); own.set(f, s); }
    else s = shared = step(shared);
    return (s - 1) / 2147483646 };
  const st = window.setTimeout; window.setTimeout = (f, ms, ...a) => st(f, ms === 14000 ? 2147483647 : ms, ...a);
  const si = window.setInterval; window.setInterval = (f, ms, ...a) => si(f, ms === 3000 ? 2147483647 : ms, ...a);
  const t0 = Date.now(); Date.now = () => t0; })();"""

DUMP = r"""() => {
  document.getAnimations().forEach(a => { try { const e = a.effect && a.effect.getComputedTiming().endTime;
    if (e !== Infinity && isFinite(e)) a.finish(); else { a.pause(); a.currentTime = 0 } } catch (_) {} });
  document.querySelectorAll('video, audio').forEach(v => { try { v.pause() } catch (_) {} });
  let fr = document.getElementById('__gate_frame');
  if (!fr) { fr = document.createElement('iframe'); fr.id = '__gate_frame'; fr.style.cssText = 'position:absolute;width:0;height:0;border:0;visibility:hidden';
    document.documentElement.appendChild(fr) }
  const fd = fr.contentDocument, defs = {};
  const def = tag => { if (!defs[tag]) { const e = fd.createElementNS(tag === 'svg' || tag === 'path' || tag === 'rect' || tag === 'circle' || tag === 'g' || tag === 'line' || tag === 'polyline' || tag === 'polygon' || tag === 'use' || tag === 'ellipse' ? 'http://www.w3.org/2000/svg' : 'http://www.w3.org/1999/xhtml', tag);
    fd.body.appendChild(e); const cs = fr.contentWindow.getComputedStyle(e), o = {}; for (const p of cs) o[p] = cs.getPropertyValue(p); defs[tag] = o; e.remove() } return defs[tag] };
  const SKIP = new Set(['transition-duration', 'animation-play-state']);
  const style = (el, pseudo, tag) => { const cs = getComputedStyle(el, pseudo), d = def(tag), o = {};
    for (const p of cs) { if (SKIP.has(p)) continue; const v = cs.getPropertyValue(p); if (v !== d[p]) o[p] = v } return o };
  const path = el => { const a = []; for (let e = el; e && e !== document.documentElement; e = e.parentElement) {
    let i = 1; for (let s = e.previousElementSibling; s; s = s.previousElementSibling) if (s.tagName === e.tagName) i++;
    a.push(e.tagName.toLowerCase() + (e.id ? '#' + e.id : '') + ':' + i) } return a.reverse().join('>') };
  const R = v => Math.round(v * 4) / 4, out = {};
  for (const el of document.querySelectorAll('body, body *')) {
    if (el.id === '__gate_frame' || el.closest('#__gate_frame')) continue;
    if (el.checkVisibility && !el.checkVisibility()) continue;
    const tag = el.tagName.toLowerCase(), r = el.getBoundingClientRect(), k = path(el);
    out[k] = { box: [R(r.x), R(r.y + scrollY), R(r.width), R(r.height)], s: style(el, null, tag) };
    for (const ps of ['::before', '::after']) { const c = getComputedStyle(el, ps).content;
      if (c && c !== 'none' && c !== 'normal') out[k + ps] = { s: style(el, ps, tag) } }
  }
  return { scrollY, out } }"""


def serve():
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a): pass
    h = functools.partial(Quiet, directory=ROOT)
    socketserver.TCPServer.allow_reuse_address = True
    srv = socketserver.ThreadingTCPServer(('127.0.0.1', 0), h)
    srv.handle_error = lambda *a: None   # (a browser dropping a video request mid-way is not news)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, 'http://127.0.0.1:%d' % srv.server_address[1]


def run(base):
    only = set(filter(None, os.environ.get('ONLY', '').split(',')))
    res = {}
    with sync_playwright() as p:
        for size, opts in SIZES.items():
            br = p.chromium.launch(executable_path='/usr/bin/google-chrome', args=GPU + ([] if size == 'phone' else [MOUSE]))
            for name, url, steps in STATES:
                key = size + ':' + name
                if only and key not in only: continue
                ctx = br.new_context(**opts); ctx.add_init_script(INIT); pg = ctx.new_page()
                errs = []; pg.on('pageerror', lambda e: errs.append(str(e)[:200]))
                pg.goto(base + url + (('?glide=' + os.environ['GLIDE']) if os.environ.get('GLIDE') else ''), wait_until='load', timeout=60000)   # (GLIDE=chip: the trial glides must end exactly where the others do)
                pg.wait_for_timeout(2500)
                if steps: pg.wait_for_function('!!window.openSection', timeout=30000)
                for st in steps:
                    if st[0] == 'js':
                        if len(st) > 2: pg.evaluate(st[1], st[2])
                        else: pg.evaluate('() => { ' + st[1] + ' }')
                    elif st[0] == 'wait': pg.wait_for_timeout(st[1])
                    elif st[0] == 'idle': pg.wait_for_timeout(300); pg.evaluate(WAIT_IDLE)
                pg.evaluate('() => document.fonts.ready'); pg.wait_for_timeout(700)
                d = pg.evaluate(DUMP); d['errs'] = errs
                res[key] = d
                print('  %-18s %5d elements%s' % (key, len(d['out']), ('  ERRORS ' + '; '.join(errs)) if errs else ''), flush=True)
                ctx.close()
            br.close()
    return res


_ORIGIN = re.compile(r'https?://127\.0\.0\.1:\d+')


def _star_layers(d):
    """body-level blocks of 3+ <i> children: the chalk stars, placed at random by design (they are never moved once placed,
    but where they land differs from one load to the next)."""
    c = {}
    for k in d:
        m = re.match(r'(body:1>div:\d+)>i:\d+$', k)
        if m: c[m.group(1)] = c.get(m.group(1), 0) + 1
    return {p for p, n in c.items() if n >= 3}


def diff(a, b):
    """(element, property) pairs that differ between two runs of one state."""
    out = []
    stars = _star_layers(a) | _star_layers(b)
    norm = lambda v: re.sub(r'-?\d+\.\d+', lambda m: '%.2f' % float(m.group()), _ORIGIN.sub('', v)) if isinstance(v, str) else v   # (no port; lengths to 1/100 px)
    for k in set(a) | set(b):
        if k.split('>i:')[0] in stars and re.search(r'>i:\d+(::\w+)?$', k): continue
        x, y = a.get(k), b.get(k)
        if x is None or y is None: out.append((k, '<present>', x is not None, y is not None)); continue
        if x.get('box') != y.get('box'): out.append((k, '<box>', x.get('box'), y.get('box')))
        xs, ys = x['s'], y['s']
        for p in set(xs) | set(ys):
            if norm(xs.get(p)) != norm(ys.get(p)): out.append((k, p, xs.get(p), ys.get(p)))
    return out


def main():
    mode, outdir = sys.argv[1], sys.argv[2]
    if os.path.abspath(outdir).startswith(ROOT): sys.exit('keep gate output out of the repo')
    os.makedirs(outdir, exist_ok=True)
    srv, base = serve()
    if mode == 'record':
        print('baseline, run 1'); r1 = run(base)
        print('baseline, run 2 (to learn the noise)'); r2 = run(base)
        noise = {k: sorted({(e, p) for e, p, *_ in diff(r1[k]['out'], r2[k]['out'])}) for k in r1}
        with gzip.open(os.path.join(outdir, 'baseline.json.gz'), 'wt') as f: json.dump({'res': r1, 'noise': noise}, f)
        print('recorded %d states; noisy pairs: %d' % (len(r1), sum(map(len, noise.values()))))
        return
    with gzip.open(os.path.join(outdir, 'baseline.json.gz'), 'rt') as f: bl = json.load(f)
    if mode == 'rescore':
        with gzip.open(os.path.join(outdir, 'last_check.json.gz'), 'rt') as f: r = json.load(f)
    else:
        print('checking'); r = run(base)
        with gzip.open(os.path.join(outdir, 'last_check.json.gz'), 'wt') as f: json.dump(r, f)
    bad = 0
    for k, d in r.items():
        if k not in bl['res']: continue
        noise = {tuple(x) for x in bl['noise'].get(k, [])}
        ch = [c for c in diff(bl['res'][k]['out'], d['out']) if (c[0], c[1]) not in noise]
        if d['errs']: print('%s: page errors %s' % (k, d['errs'])); bad += 1
        if not ch: continue
        bad += 1
        byp = {}
        for e, p, x, y in ch: byp.setdefault(p, []).append((e, x, y))
        print('\n%s: %d changes' % (k, len(ch)))
        for p, l in sorted(byp.items(), key=lambda t: -len(t[1]))[:15]:
            e, x, y = l[0]
            print('  %-26s x%-4d e.g. %s\n      %r -> %r' % (p, len(l), e[-90:], str(x)[:120], str(y)[:120]))
    print('\nPASS: nothing moved' if not bad else '\nFAIL: %d states changed' % bad)
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
