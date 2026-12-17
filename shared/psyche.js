/* ════════════════════════════════════════════════════════════════════
   PSYCHE: the homepage's psychedelic layer. Pairs with shared/psyche.css.

     field      liquid-chrome / acid-wash gradient behind the page, warped
                by scroll velocity and pointer acceleration (the frosted
                glass panels in psyche.css refract it)
     ripple     a refraction ring across the viewport on button presses

   Everything decorative stops under prefers-reduced-motion and can be
   switched off from the search palette ("Turn effects off").
   ════════════════════════════════════════════════════════════════════ */
(() => {
  'use strict';
  requestAnimationFrame(() => setTimeout(init, 0));
  function init() {
  const doc = document, root = doc.documentElement;
  const $ = (s, el = doc) => el.querySelector(s);
  const $$ = (s, el = doc) => [...el.querySelectorAll(s)];
  const reduce = matchMedia('(prefers-reduced-motion: reduce)');
  const finePointer = matchMedia('(hover: hover) and (pointer: fine)').matches;
  const store = {
    get: (k) => { try { return localStorage.getItem(k); } catch { return null; } },
    set: (k, v) => { try { localStorage.setItem(k, v); } catch {} },
  };
  let fxPref = store.get('psy-fx') !== 'off';
  const fxOn = () => fxPref && !reduce.matches;
  const announce = (m) => window.kinetic?.announce?.(m);
  function syncFx() { root.classList.toggle('psy-calm', !fxOn()); field.redraw(); stars.redraw(); }
  reduce.addEventListener?.('change', () => syncFx());

  root.classList.add('psy');
  // the saved choice applies from the first frame, not only after a toggle
  root.classList.toggle('psy-calm', !fxOn());

  // ── SHARED POINTER + SCROLL STATE ────────────────────────────────
  const ptr = { x: innerWidth / 2, y: innerHeight / 2, vx: 0, vy: 0, t: 0, energy: 0 };
  addEventListener('pointermove', (e) => {
    const now = performance.now(), dt = Math.max(8, now - (ptr.t || now - 16));
    const vx = (e.clientX - ptr.x) / dt, vy = (e.clientY - ptr.y) / dt;
    const acc = Math.hypot(vx - ptr.vx, vy - ptr.vy);   // px/ms change: "acceleration"
    ptr.energy = Math.min(0.8, ptr.energy + acc * 0.12);
    ptr.x = e.clientX; ptr.y = e.clientY; ptr.vx = vx; ptr.vy = vy; ptr.t = now;
    field.wake();
  }, { passive: true });
  // The window's size and scroll position, kept here so the per-frame code never has to ask the browser for them.
  // Asking (scrollY, innerHeight, clientWidth) in the middle of a frame makes the browser stop and recompute the
  // page's styles on the spot, and then again at the end of the frame once the stars have moved: twice the work.
  // The scroll position is noted when the browser reports a scroll, the size when it reports a resize.
  // While the full-screen player (or the video viewer) covers the page, the sky behind it holds still. Both are
  // nearly opaque, blurred sheets: nothing behind them can be made out, yet every change behind them made the
  // graphics card blur the whole screen again on every frame.
  // One shared beat (every 111 ms, counted from the page's own clock) for everything that only needs to move a few times
  // a second while the page is still: the haze, the stars' boil, and the stepped animations kinetic.js drives. Each
  // used to wake the page on its own schedule, some thirty frames a second between them; waking on the same beat they
  // share one frame, about nine a second.
  const BEAT = 111, toBeat = () => { const n = performance.now(); return Math.max(8, Math.ceil((n + 4) / BEAT) * BEAT - n); };
  let musicLive = false;   // set by the stars' loop: music playing (or still fading out)
  const fsEl = document.getElementById('fs-player'), lbEl = document.querySelector('.vid-lightbox');
  const veiled = () => !!((fsEl && fsEl.classList.contains('open')) || (lbEl && lbEl.classList.contains('open')));
  const view = { sy: scrollY, vh: innerHeight, iw: innerWidth, w: document.documentElement.clientWidth };
  const measureView = () => { view.vh = innerHeight; view.iw = innerWidth; view.w = document.documentElement.clientWidth; view.sy = scrollY; };
  addEventListener('resize', measureView, { passive: true });
  let scrollVel = 0, lastScrollY = scrollY, lastScrollT = performance.now();
  addEventListener('scroll', () => {
    const now = performance.now(), dt = Math.max(8, now - lastScrollT), y = view.sy = scrollY;
    scrollVel = scrollVel * 0.6 + ((y - lastScrollY) / dt) * 0.4;   // px/ms, smoothed
    lastScrollY = y; lastScrollT = now;
    field.wake();
  }, { passive: true });

  // How far the sky has turned to music so far (radians). The stars add to it while a song plays;
  // the haze below is drawn turned by the same amount, so the colours wheel round with the stars.
  let skyTurn = 0;

  // ── FIELD: liquid chrome + acid wash ─────────────────────────────
  // A low-resolution canvas (1/20 of the viewport) painted per pixel with a
  // domain-warped sine field, mapped through an ultraviolet / magenta /
  // chrome / lime palette with specular "metal" bands, then stretched
  // smooth by the browser. ~4k pixels a frame at 20 fps: cheap.
  const field = (() => {
    const cv = doc.createElement('canvas');
    cv.className = 'psy-field'; cv.setAttribute('aria-hidden', 'true');
    doc.body.prepend(cv);
    const ctx = cv.getContext('2d', { alpha: false });
    const soft = 'filter' in ctx, src = soft ? doc.createElement('canvas') : null, sctx = soft ? src.getContext('2d') : null;
    if (!soft) cv.classList.add('psy-field--cssblur');   // a browser whose canvas cannot blur keeps the CSS blur
    // (only the retro spectrum - leaf, sunflower, tangerine, brick, plum, cerulean - round and back: owner, 2026-11-28)
    const STOPS = [[97, 187, 70], [253, 184, 39], [245, 130, 31], [224, 58, 62], [150, 61, 151], [0, 157, 220], [97, 187, 70]];
    const LUT = new Uint8ClampedArray(256 * 3);
    for (let i = 0; i < 256; i++) {
      const f = (i / 255) * (STOPS.length - 1), k = Math.min(STOPS.length - 2, Math.floor(f)), u = f - k;
      const s = u * u * (3 - 2 * u);   // smoothstep between stops: glossy rather than banded
      for (let c = 0; c < 3; c++) LUT[i * 3 + c] = STOPS[k][c] + (STOPS[k + 1][c] - STOPS[k][c]) * s;
    }
    let img = null, w = 0, h = 0, t = Math.random() * 100, phase = 0, mx = 0.5, my = 0.5, raf = 0, tmo = 0, last = 0, idleUntil = 0;
    function size() {
      // 1/20 of the viewport: the field sits faint and blurred behind the page,
      // so a quarter of the old pixel count looks identical and costs far less.
      w = Math.max(24, Math.min(110, Math.ceil(innerWidth / 20)));
      h = Math.max(24, Math.min(80, Math.ceil(innerHeight / 20)));
      cv.width = w; cv.height = h; img = ctx.createImageData(w, h);
      if (soft) { src.width = w; src.height = h; }
    }
    function paint() {
      const d = img.data, sin = Math.sin, cos = Math.cos, ar = w / h;
      const warp = 0.85 + ptr.energy * 0.15, px = (mx - 0.5) * 2.2, py = (my - 0.5) * 2.2;
      // The whole picture is turned about the middle of the screen by the sky's turn (same way and pace as the stars).
      const cx = 1.5 * ar, cy = 1.5, rc = cos(skyTurn), rs = sin(skyTurn);
      // The colour at a point of the field (its place in LUT).
      const at = (x0, y0) => {
        const x = cx + x0 * rc + y0 * rs, y = cy - x0 * rs + y0 * rc;
        const q1 = sin(x * 1.3 + t * 0.7 + px) + sin(y * 1.7 - t * 0.5);
        const q2 = sin(y * 1.1 + t * 0.6 + py) + cos(x * 1.5 + t * 0.4);
        return (((sin((x + q1 * warp) * 1.4 + (y + q2 * warp) * 1.1 + t * 0.3 + phase) * 0.5 + 0.5) * 255) | 0) * 3;
      };
      // THE BLACK HOLE'S PULL (owner, 2026-12-02: "have the black hole pull all color and manipulate it and swirl it,
      // including the rainbow haze layer"). While the black hole behind the About photos is on screen (the orbit script
      // in the page says where: window.psyHole, in screen pixels), the haze round it is no longer drawn where it lies:
      // each dot shows the colour from a place further out and further back round the hole, more so the nearer the hole
      // it is - so the colours are wound into a spiral, turn round the hole (quicker the nearer) and stream in toward it.
      // To flow without end, two copies of that pull are drawn half a turn of an 8 s clock apart and faded one into the
      // other, each restarting only while it is the faint one. Out at 1.7 ring-widths the pull is nil and the haze is itself.
      const hole = window.psyHole, ho = hole && hole.on && hole.r > 0 ? hole : null;
      const sxp = view.iw / w, syp = view.vh / h, kx = 3 * ar / view.iw, ky = 3 / view.vh;
      const pa = (performance.now() / 8000) % 1, ta = (pa - 0.5) * 8, tb = (((pa + 0.5) % 1) - 0.5) * 8, wA = 1 - Math.abs(2 * pa - 1), wB = 1 - wA;
      let o = 0;
      for (let j = 0; j < h; j++) {
        const y0 = (j / h) * 3 - cy;
        for (let i = 0; i < w; i++) {
          let pulled = false;
          if (ho) {
            const dx = (i + 0.5) * sxp - ho.x, dy = (j + 0.5) * syp - ho.y, rho = Math.sqrt(dx * dx + dy * dy) / ho.r;
            if (rho < 1.7) {
              let g = Math.min(1, (1.7 - rho) / 1.3); g = g * g * (3 - 2 * g);
              const om = 0.5 / Math.pow(rho + 0.2, 1.2), tw = 1.3 / (rho + 0.3);
              let a = -g * (om * ta + tw), sc = Math.exp(g * 0.12 * ta), c = cos(a), n = sin(a);
              const A = at((ho.x + (dx * c - dy * n) * sc) * kx - cx, (ho.y + (dx * n + dy * c) * sc) * ky - cy);
              a = -g * (om * tb + tw); sc = Math.exp(g * 0.12 * tb); c = cos(a); n = sin(a);
              const B = at((ho.x + (dx * c - dy * n) * sc) * kx - cx, (ho.y + (dx * n + dy * c) * sc) * ky - cy);
              d[o] = LUT[A] * wA + LUT[B] * wB; d[o + 1] = LUT[A + 1] * wA + LUT[B + 1] * wB; d[o + 2] = LUT[A + 2] * wA + LUT[B + 2] * wB;
              pulled = true;
            }
          }
          if (!pulled) { const L = at((i / w) * 3 * ar - cx, y0); d[o] = LUT[L]; d[o + 1] = LUT[L + 1]; d[o + 2] = LUT[L + 2]; }
          d[o + 3] = 255;
          o += 4;
        }
      }
      // The haze is softened here, on the tiny picture (a 2-dot blur of ~72x45 dots costs nothing), not by a CSS blur
      // of the whole screen, which the browser had to recompute on every repaint. Drawn slightly oversize so the blur
      // has picture, not empty edge, to pull from.
      if (soft) { sctx.putImageData(img, 0, 0); ctx.filter = 'blur(2px) saturate(.9)'; ctx.drawImage(src, -2, -2, w + 4, h + 4); }
      else ctx.putImageData(img, 0, 0);
    }
    const pulling = () => !!(window.psyHole && window.psyHole.on);
    function frame(now) {
      raf = 0;
      if (doc.hidden || !fxOn()) return;   // effects off: the haze holds still
      // 20 fps is plenty for a slow, blurred liquid (and none at all while the player covers it). When nothing is
      // stirring it (no scrolling or pointer for four seconds, no music) it only creeps, and 12 fps shows the same
      // thing: each repaint of the haze makes the graphics card redo every frosted panel in front of it.
      // (and not while a card glides open or shut: each new picture of the haze made the graphics card redo every frosted panel in
      // front of it, in the middle of the glide - and a press wakes the haze to its quicker pace just as one starts. It holds still
      // for that half second and goes on from where it was. Owner, 2026-12-17: "attack this problem more aggressively".)
      const gliding = window._glidesOn > 0 && performance.now() - (window._glideT || 0) < 1500;
      if (gliding) last = now - 10;
      if (!gliding && now - last >= (now > idleUntil && !musicLive && !pulling() ? 90 : 50) && !veiled()) {
        const dt = Math.min(0.1, (now - (last || now)) / 1000);
        last = now;
        const v = Math.min(3, Math.abs(scrollVel));
        t += dt * (0.04 + v * 0.12);                 // fast scrolling stirs the liquid
        phase += scrollVel * dt * 0.3;              // ...and rolls the colour bands with it
        scrollVel *= 0.9;
        ptr.energy *= 0.94;                         // pointer acceleration decays
        mx += (ptr.x / view.iw - mx) * 0.05;
        my += (ptr.y / view.vh - my) * 0.05;
        paint();
      }
      // Sleep until the next repaint is due, then take one frame. (It used to ask for a frame every 1/60 s and
      // mostly do nothing in it; each of those still cost the browser a full pass over the page, so a page sitting
      // idle was producing sixty frames a second to show twelve.)
      const calm = now > idleUntil && !musicLive && !pulling();   // (the black hole's swirl keeps the haze at its livelier pace while About is on screen)
      const wait = veiled() ? 250 : calm ? toBeat() + 6 : 50 - (now - last);
      if (wait > 24 || calm) { raf = -1; tmo = setTimeout(() => { raf = requestAnimationFrame(frame); }, calm ? wait - 6 : wait - 10); }
      else raf = requestAnimationFrame(frame);
    }
    function wake() {
      if (!fxOn()) return;
      idleUntil = performance.now() + 4000;
      if (!raf) raf = requestAnimationFrame(frame);
    }
    size(); paint();
    addEventListener('resize', () => { size(); paint(); }, { passive: true });
    doc.addEventListener('visibilitychange', () => { if (!doc.hidden && fxOn()) wake(); });
    // It always drifts slowly while effects are on (that's the point); the
    // wake() calls just make sure a sleeping tab picks back up at once.
    if (fxOn()) wake();
    return { wake, cv, redraw() { if (fxOn()) wake(); else { cancelAnimationFrame(raf); clearTimeout(tmo); raf = 0; paint(); } }, get idle() { return idleUntil; } };
  })();

  // ── RIPPLE: a refraction ring across the viewport ────────────────
  doc.addEventListener('click', (e) => {
    return;   // ripple on presses switched off (Nov 2026)
    const b = e.target.closest?.('button, a, [role="button"], .vid-card, .rel-card');
    if (!b) return;
    const rp = doc.createElement('div');
    rp.className = 'psy-ripple'; rp.setAttribute('aria-hidden', 'true');
    rp.style.setProperty('--x', e.clientX + 'px'); rp.style.setProperty('--y', e.clientY + 'px');
    doc.body.append(rp);
    const max = Math.hypot(Math.max(e.clientX, innerWidth - e.clientX), Math.max(e.clientY, innerHeight - e.clientY)) + 60;
    const t0 = performance.now(), D = 600;
    (function step(now) {
      const p = Math.min(1, (now - t0) / D), ease = 1 - Math.pow(1 - p, 3);
      rp.style.setProperty('--r', (ease * max).toFixed(1) + 'px');
      rp.style.opacity = String(0.3 * (1 - p * p));
      if (p < 1) requestAnimationFrame(step); else rp.remove();
    })(t0);
  }, { capture: true, passive: true });

  // ── STARS: hand-drawn in white chalk, boiling like stop motion ──
  // Six basic hollow stars drawn in chalk, each drawn three times with fresh
  // hand wobble and grain (Images/chalk-stars.webp, made by
  // scripts/make_chalk_stars.py: rows are designs, columns the three
  // frames). Cycling the frames makes the lines "boil" the way hand-drawn
  // stop motion does. They're scattered over the space-black page.
  //
  // Placement: the page is measured on every layout (text, cards, photos,
  // buttons become no-go areas). Each star tries a few hundred spots and
  // takes the one with the most room, furthest from the others, so the
  // sky fills evenly. Redone when the layout changes.
  //
  // Animation is shot "on threes" (8 frames a second), no smooth tweens:
  // the stars on screen boil and jitter a pixel or so every frame; while
  // you scroll they also turn in hard clicks and swell in steps; a fast
  // scroll knocks them about. Every star is there from the start (no
  // pop-in), and stars added later are only ever placed off screen. Still under reduced motion or with effects off.
  // PINNED (owner, 2026-11-22: "remove the duck and stars for now, put a pin in them"): the stars are switched off, not
  // deleted - set STARS_PINNED to false to bring them back exactly as they were (their drawing sheet is not downloaded
  // while pinned, since nothing asks for it).
  const STARS_PINNED = false;
  const stars = STARS_PINNED ? { redraw() {} } : (() => {
    const FRAMES = 3, DESIGNS = 6;   // six hand-drawn hollow stars
    // Each star is chalked in a faint version of one of these colours
    // (#61BB46 #FDB827 #F5821F #E03A3E #963D97 #009DDC #6B2222, each 40% of the way to white).
    const COLORS = ['#61BB46', '#FDB827', '#F5821F', '#E03A3E', '#963D97', '#009DDC'];   // (owner, 2026-12-05 late: "ensure the rainbow haze and stars and the logo gradient is restricted to this pallet" - the six stripes exactly: green, yellow, orange, red, purple, blue; they were faint tints of the old six plus a brown-red. The pick is still one rnd() per star, so no star moves)
    let seed = 11;   // fixed seed: the same sky on every visit
    const rnd = () => { seed = (seed + 0x6D2B79F5) | 0; let t = Math.imul(seed ^ (seed >>> 15), 1 | seed); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
    const snap = (v, s) => Math.round(v / s) * s;
    const layer = doc.createElement('div');
    layer.className = 'cut-stars'; layer.setAttribute('aria-hidden', 'true');
    doc.body.append(layer);
    let placed = [];

    // ── measuring the page ──
    // An occupancy grid (8px cells): content is marked with a margin; a
    // summed-area table answers "is this box clear?" at once, and each
    // column knows the nearest content above every row (thread anchors).
    const G = 8, M = 12;
    // (psyche.css lays out every section up front while the stars are on:
    // sections that only laid out when scrolled near changed the page's
    // height mid-scroll and the sky had to be re-placed.)
    function measure() {
      layer.style.height = '0px';   // don't let the layer's own height count as page (it would only ever grow)
      const W = doc.documentElement.clientWidth, H = doc.documentElement.scrollHeight, sy = scrollY;
      const cols = Math.ceil(W / G), rows = Math.ceil(H / G), occ = new Uint8Array(cols * rows);
      // A second map for the turning sky. Solid pictures are left off it: the stars are drawn behind the
      // page, so one that drifts under a picture is simply covered by it and need not fade out first.
      const hard = new Uint8Array(cols * rows), covers = [], boxes = [], texts = [];
      const mark = (x0, y0, x1, y1, m = M) => {
        const c0 = Math.max(0, Math.floor((x0 - m) / G)), c1 = Math.min(cols - 1, Math.floor((x1 + m) / G));
        const r0 = Math.max(0, Math.floor((y0 - m) / G)), r1 = Math.min(rows - 1, Math.floor((y1 + m) / G));
        for (let r = r0; r <= r1; r++) occ.fill(1, r * cols + c0, r * cols + c1 + 1);
        if (soft !== 1) (soft ? texts : boxes).push([x0, y0, x1, y1, Math.min(m, 5)]);   // (the turning sky may come closer to things than a resting star is ever placed)
      };
      let soft = 0;   // what is being marked: 0 a box, 1 a solid picture, 2 words
      const hero = $('.hero-split');
      if (hero) mark(0, 0, W, hero.getBoundingClientRect().bottom + sy, 0);   // the hero (and above) is off limits
      // (the quote at the foot takes turns with others in the same box - it keeps the size of the tallest: the whole box is
      // words, not just the quote showing when the sky was mapped. A star placed beside a short quote sat inside the next,
      // longer one, between its words - polish, 2026-12-15)
      for (const qw of $$('.bio-wall--bottom')) { const r = qw.getBoundingClientRect(); if (r.width && r.height) { soft = 2; mark(r.left, r.top + sy, r.right, r.bottom + sy); soft = 0; } }
      const rg = doc.createRange();
      for (const reg of [...$$('main > section:not(.hero-split)'), $('footer')]) {
        if (!reg) continue;
        // A section with its own background: don't let a star straddle its edges.
        const rcs = getComputedStyle(reg), rr = reg.getBoundingClientRect();
        // (A full-width section's edges run across the page. A card's - narrower than the page - run along the card only,
        // and down its sides too: the lines used to cross the whole page at every card's top and foot, so when a card
        // opened or shut and those lines moved, they swept through the stars in the margins beside it and took them out:
        // owner, 2026-12-02, "stars dissapear sometimes when i expand some cards".)
        if (!/rgba\(0, 0, 0, 0\)|transparent/.test(rcs.backgroundColor)) {
          if (rr.width < W * 0.92) { mark(rr.left, rr.top + sy, rr.right, rr.top + sy); mark(rr.left, rr.bottom + sy, rr.right, rr.bottom + sy); mark(rr.left, rr.top + sy, rr.left, rr.bottom + sy); mark(rr.right, rr.top + sy, rr.right, rr.bottom + sy); }
          else { mark(0, rr.top + sy, W, rr.top + sy); mark(0, rr.bottom + sy, W, rr.bottom + sy); }
        }
        for (const band of reg.querySelectorAll(':scope > *')) {   // full-width coloured bands inside it (the footer's bar)
          const br = band.getBoundingClientRect(), bcs = getComputedStyle(band);
          if (br.width >= W * 0.92 && br.height > 0 && !/rgba\(0, 0, 0, 0\)|transparent/.test(bcs.backgroundColor)) { mark(0, br.top + sy, W, br.top + sy); mark(0, br.bottom + sy, W, br.bottom + sy); }
        }
        // Once something is marked as a solid box (a card, a button), whatever lies wholly inside it adds nothing to the
        // map, so it is passed over without asking for its styles or measuring its words: that was most of the work
        // of mapping the page (cards hold the tracklists). A picture inside a box is still noted, as cover for stars.
        let boxEl = null, bx0 = 0, by0 = 0, bx1 = 0, by1 = 0;
        for (const e of reg.querySelectorAll('*')) {
          if (e.className === 'about-hole') continue;   // (the black hole's drawing surface lies behind About: it is sky, not content)
          const r = e.getBoundingClientRect();
          if (r.width < 1 || r.height < 1) continue;
          if (boxEl) {
            if (!boxEl.contains(e)) boxEl = null;
            else if (r.left >= bx0 - 2 && r.top >= by0 - 2 && r.right <= bx1 + 2 && r.bottom <= by1 + 2) {
              if (r.width > 40 && r.height > 40 && /^(IMG|VIDEO|IFRAME)$/.test(e.tagName)) { const c2 = getComputedStyle(e); if (c2.visibility !== 'hidden' && c2.display !== 'none' && +c2.opacity > 0.98) covers.push([r.left, r.top + sy, r.right, r.bottom + sy]); }
              continue;
            }
          }
          const cs = getComputedStyle(e);
          // (Faded-out elements still count: they fade in as you scroll to them.)
          if (cs.visibility === 'hidden' || cs.display === 'none') continue;
          const box = /^(IMG|VIDEO|CANVAS|IFRAME|INPUT|BUTTON|TEXTAREA|SELECT|svg)$/.test(e.tagName)
            || (r.width < W * 0.92 && (!/rgba\(0, 0, 0, 0\)|transparent/.test(cs.backgroundColor) || cs.backgroundImage !== 'none' || parseFloat(cs.borderTopWidth) > 0 || cs.boxShadow !== 'none'));
          if (box) {
            soft = /^(IMG|VIDEO|IFRAME)$/.test(e.tagName) && +cs.opacity > 0.98 && r.width > 40 && r.height > 40 ? 1 : 0;
            if (soft) covers.push([r.left, r.top + sy, r.right, r.bottom + sy]);
            mark(r.left, r.top + sy, r.right, r.bottom + sy); soft = 0;
            if (!boxEl || !boxEl.contains(e)) { boxEl = e; bx0 = r.left; by0 = r.top; bx1 = r.right; by1 = r.bottom; }
            continue;
          }
          for (const n of e.childNodes) {
            if (n.nodeType !== 3 || !n.nodeValue.trim()) continue;
            rg.selectNodeContents(n);
            soft = 2; for (const q of rg.getClientRects()) if (q.width) mark(q.left, q.top + sy, q.right, q.bottom + sy); soft = 0;
          }
        }
      }
      mark(0, 0, 4, H, 0); mark(W - 4, 0, W, H, 0);   // keep off the very edges
      // The turning sky's map. Boxes first; then a picture clears itself and the rim round it (the edge of the card
      // it sits in), so a star can slide under it from open space; then words; and last, whatever lies wholly
      // under a picture (a title printed over it) is cleared again, since the picture covers the star anyway.
      const put = (v, x0, y0, x1, y1, n) => {
        const c0 = Math.max(0, Math.floor((x0 - n) / G)), c1 = Math.min(cols - 1, Math.floor((x1 + n) / G)), r0 = Math.max(0, Math.floor((y0 - n) / G)), r1 = Math.min(rows - 1, Math.floor((y1 + n) / G));
        for (let r = r0; r <= r1; r++) if (c1 >= c0) hard.fill(v, r * cols + c0, r * cols + c1 + 1);
      };
      for (const [x0, y0, x1, y1, n] of boxes) put(1, x0, y0, x1, y1, n);
      for (const [x0, y0, x1, y1] of covers) put(0, x0, y0, x1, y1, 8);
      for (const [x0, y0, x1, y1, n] of texts) put(1, x0, y0, x1, y1, n);
      for (const [x0, y0, x1, y1] of covers) put(0, x0 + G, y0 + G, x1 - G - 1, y1 - G - 1, 0);
      const sum = (g) => { const t = new Int32Array((cols + 1) * (rows + 1)); for (let r = 0; r < rows; r++) { let run = 0; for (let c = 0; c < cols; c++) { run += g[r * cols + c]; t[(r + 1) * (cols + 1) + c + 1] = t[r * (cols + 1) + c + 1] + run; } } return t; };
      const sat = sum(occ), sat2 = sum(hard);
      const above = new Int32Array(cols * rows).fill(-1);   // row index of the nearest content cell above
      for (let c = 0; c < cols; c++) { let last = -1; for (let r = 0; r < rows; r++) { if (occ[r * cols + c]) last = r; else above[r * cols + c] = last; } }
      const free = (x0, y0, x1, y1) => {
        const c0 = Math.floor(x0 / G), c1 = Math.ceil(x1 / G), r0 = Math.floor(y0 / G), r1 = Math.ceil(y1 / G);
        if (c0 < 0 || r0 < 0 || c1 > cols || r1 > rows) return false;
        return sat[r1 * (cols + 1) + c1] - sat[r0 * (cols + 1) + c1] - sat[r1 * (cols + 1) + c0] + sat[r0 * (cols + 1) + c0] === 0;
      };
      // pass: may a star be there while the sky turns (open space, or behind a picture)?
      const pass = (x0, y0, x1, y1) => {
        const c0 = Math.floor(x0 / G), c1 = Math.ceil(x1 / G), r0 = Math.floor(y0 / G), r1 = Math.ceil(y1 / G);
        if (c0 < 0 || r0 < 0 || c1 > cols || r1 > rows) return false;
        return sat2[r1 * (cols + 1) + c1] - sat2[r0 * (cols + 1) + c1] - sat2[r1 * (cols + 1) + c0] + sat2[r0 * (cols + 1) + c0] === 0;
      };
      const ceiling = (x, y) => { const c = Math.floor(x / G), r = Math.floor(y / G); if (c < 0 || c >= cols || r < 0 || r >= rows) return null; const a = above[r * cols + c]; return a < 0 ? null : (a + 1) * G - M + 2; };
      const top = hero ? hero.getBoundingClientRect().bottom + sy : 0;
      // under: is this square wholly behind one solid picture (so nothing of a star there can be seen)?
      const under = (x0, y0, x1, y1) => covers.some((c) => x0 >= c[0] && y0 >= c[1] && x1 <= c[2] && y1 <= c[3]);
      // The white zone has stars again, placed and behaving like every other star (owner, 2026-11-25: "add the dark stars
      // back to the white section. make them behave the same as any other star"); the layer's difference blend turns them
      // dark on the white. (It had none: owner's earlier "disable the stars in the white zone from being possible".)
      const freeTop = null;
      return { W, H, top, free, pass, under, ceiling, freeTop };
    }

    let rt = 0;   // pending repair timer
    // ── placing the sky ──
    // Each star belongs to a section, at an offset from its top, so when
    // content above it grows or shrinks (a tracklist opens, the player
    // docks, a phone's address bar slides away) it moves with its section
    // instead of the whole sky being thrown away and re-placed.
    const SIZES = [[56, 72, 1.3], [32, 46, 3.6], [16, 24, 5]];   // [min px, max px, stars per million px²]
    const regions = () => [...$$('main > section:not(.hero-split)'), $('footer')].filter(Boolean);
    function place(map, s, cls, count, avoidView) {
      const [lo, hi] = SIZES[cls], secs = regions().map((el) => { const r = el.getBoundingClientRect(); return { el, top: r.top + scrollY, bottom: r.bottom + scrollY }; });
      for (let k = 0; k < count; k++) {
        const d = Math.floor(rnd() * DESIGNS);
        const size = (lo + rnd() * (hi - lo)) * s, R = size / 2, gap = size * 1.4 + 18 * s;
        let best = null;
        for (let tries = 0; tries < 260; tries++) {
          const x = R + 8 + rnd() * (map.W - 2 * R - 16), cy = map.top + R + 8 + rnd() * (map.H - map.top - 2 * R - 16);
          const pad = R * 0.2 + 4;   // room to jitter and swell
          // When topping up, never add a star where you're looking (it would pop in) - unless the page has just grown
          // there ('fade': a press kit or tracklist opened), when the new space gets stars that fade in softly.
          if (avoidView === true && cy + R > scrollY - 50 && cy - R < scrollY + innerHeight + 50) continue;
          if (map.freeTop != null && cy + R > map.freeTop) continue;   // (no stars in the white zone)
          if (!map.free(x - R - pad, cy - R - pad, x + R + pad, cy + R + pad)) continue;
          let near = 1e9;
          for (const p of placed) near = Math.min(near, Math.hypot(p.cx - x, p.cy - cy) - p.R);
          if (near < gap) continue;
          let score = Math.min(near, gap * 3) / gap * 10 + rnd() * 5;
          for (const m of [16, 36]) if (map.free(x - R - pad - m, cy - R - pad - m, x + R + pad + m, cy + R + pad + m)) score += 6;
          if (!best || score > best.score) best = { x, cy, score };
        }
        if (!best) continue;
        const sec = secs.find((q) => best.cy >= q.top && best.cy < q.bottom) || secs[secs.length - 1];
        const o0base = Math.floor((rnd() - 0.5) * 50);
        const el = doc.createElement('i');
        el.className = 'chalk-star';
        // Always there from the start (no pop-in): a star never appears late.
        el.style.cssText = `left:${(best.x - R).toFixed(1)}px;top:${(best.cy - R).toFixed(1)}px;width:${size.toFixed(1)}px;height:${size.toFixed(1)}px;transform:rotate(${o0base}deg);background-color:${COLORS[Math.floor(rnd() * COLORS.length)]}`;
        if (avoidView === 'fade' && best.cy + R > scrollY && best.cy - R < scrollY + innerHeight) el.classList.add('chalk-star--in');   // (owner, 2026-11-23: "the space that is opened when the press kit expands is bare of stars")
        layer.append(el);
        const o = { el, d, cls, sec: sec.el, off: best.cy - sec.top, cx: best.x, cy: best.cy, R, base: o0base, spin: (rnd() < 0.5 ? -1 : 1) * (0.04 + rnd() * 0.08), ph: rnd() * 6, f: Math.floor(rnd() * FRAMES) };
        setFrame(o); placed.push(o);
      }
    }
    // Fill the sky up to its quota for the page's size (phones get fewer).
    function fill(map, avoidView = false) {
      const s = Math.max(0.7, Math.min(1.05, innerWidth / 1300)), area = (map.W * (map.H - map.top)) / 1e6;
      SIZES.forEach(([, , per], cls) => place(map, s, cls, Math.max(0, Math.round(area * per) - placed.filter((o) => o.cls === cls).length), avoidView));
      layer.style.height = map.H + 'px';
    }
    // From scratch: on first load and when the page's width changes.
    function layout() {
      seed = 11; fresh = null;
      for (const o of placed) o.el.remove();
      placed = [];
      const map = measure(); fill(map); partner(map);
      draw();
    }
    // Move every star with its section - except, when `stay` (the page grew or shrank: a press kit or tracklist opened or
    // closed), a star whose spot is still open space keeps it, and from then on belongs to whatever section it now
    // sits beside. (owner, 2026-11-27: "when i expand the epk the stars hide again. i dont want any new stars to be
    // added. but i dont want them to dissapear": the stars beside and under the press kit were carried off down the
    // page with the sections below it, leaving the screen bare as it opened.)
    function follow(stay) {
      const secs = regions().map((el) => { const r = el.getBoundingClientRect(); return { el, top: r.top + scrollY, bottom: r.bottom + scrollY }; });
      const tops = new Map(secs.map((q) => [q.el, q.top]));
      const map = stay ? measure() : null;
      fresh = map;   // (kept for the repair that follows: see repair)
      // (owner, 2026-12-02: "do not move stars. it cannot happen. just dont delete stars or move them". A star stays exactly
      // where it is on the page whatever opens, shuts, grows or shrinks round it: it is not carried along with a section,
      // not slid aside, not removed. One that a card opens over simply stays behind that card. Each is only noted against
      // the section it now sits in.)
      for (const o of placed) { const sec = secs.find((q) => o.cy >= q.top && o.cy < q.bottom) || secs[secs.length - 1]; if (sec) { o.sec = sec.el; o.off = o.cy - sec.top; } }
      unpartner();
      layer.style.height = '0px';
      layer.style.height = doc.documentElement.scrollHeight + 'px';   // the page's real height, without the layer
    }
    // When things settle: drop any star now sitting on content, top up gaps.
    let grew = false;   // the page got taller since the last repair (something opened)
    // The map follow() made when the page last changed, used once by the repair that comes after it instead of mapping
    // the same page a second time (every shown element is measured for a map: the costliest thing the stars do, and
    // at load and at every section opened it was done twice within a second). A page that changes again in between
    // goes through follow() again, which makes a new one; a change of width starts from scratch (layout).
    let fresh = null;
    function repair() {
      rt = 0; const opened = grew; grew = false;
      const map = fresh || measure(), keep = []; fresh = null;
      // (owner, 2026-11-28: "the stars appear overlapping each other and too often sometimes": since stars in open space
      // stay put when the page grows or shrinks while the rest move with their sections, a moving star could land on or
      // right beside one that stayed. Now no two stars are ever left that close: the ones on screen are kept first, so
      // a star you are looking at never vanishes; the crowding one, usually off screen, is dropped.)
      // (no star is dropped or moved here any more - not one on content, not one beside another: owner, 2026-12-02, see follow)
      // (owner, 2026-11-24: "dont add stars when the epk expands" - no star ever appears where you are looking; and
      // owner, 2026-11-28, "this part of the page is bare of stars", of a section opened further up: the space a section
      // opens gets its stars too, but only where it is out of sight at the time, so none pops in. It fills in before you
      // scroll to it.)
      // (owner, 2026-11-28: "the stars dissapear when the music section expands": the open section's new margins on screen
      // now get their stars too, fading in softly, as they do once you scroll on)
      fill(map, opened ? 'fade' : true);
      partner(map);
    }

    // The latest map of the page (what is content, what is clear), kept for the turning sky below.
    // (and if a song began while there was no map - a section had just opened - the turning sky's extra stars, which
    // could not be placed then, are placed now: it stayed thin for the whole song)
    function partner(map) { flock.map = map; if (flock.pinned && !extra.length) { try { fillSky(view.vh); } catch (e) {} } }
    function unpartner() { flock.map = null; }   // the page moved under them: no map until it is redone

    // The chalk sheet is a stencil (mask): show this star's design and boil frame.
    function setFrame(o) { const p = `${(o.f / (FRAMES - 1)) * 100}% ${(o.d / (DESIGNS - 1)) * 100}%`; o.el.style.webkitMaskPosition = p; o.el.style.maskPosition = p; }

    // ── music: while a song plays, the sky becomes a visualizer ──
    // The whole sky turns as one. Every star keeps its place among the others
    // and the entire field slowly wheels round the centre of the screen, like
    // a night sky turning (about a lap every 70 seconds, a touch quicker when
    // the bass is up); each star also swells gently with its own band (big
    // stars the bass, middle ones the mids, small ones the highs). The stars
    // are behind the page, so cards cover them as they pass, and a star is
    // faded out wherever it would otherwise show through text or sit against
    // content: it is only ever seen in open space. While it turns the sky is
    // pinned to the screen, so scrolling the page does not move the stars. Where the browser lets the
    // page listen to the player without touching its sound (captureStream:
    // Chrome, Edge) the levels are the real ones; elsewhere a steady pulse
    // stands in. On pause the sky fades out, goes back to its resting
    // arrangement, and fades in again.
    const audio = doc.getElementById('np-audio');
    const flock = { turn: 0, map: null, reset: 0, sy0: 0, pinned: false, seen: 0, target: 0, vis: [] }, TAU = Math.PI * 2, RUN = 0.28;
    const music = { on: false, amp: 0, lv: [0, 0, 0], sm: [0, 0, 0], ctx: null, an: null, src: null, buf: null, peak: [40, 40, 40] };
    function listen() {
      if (!audio || typeof audio.captureStream !== 'function') return;   // (Firefox's own version silences the player, Safari has none: both get the pulse)
      try {
        const AC = window.AudioContext || window.webkitAudioContext; if (!AC) return;
        music.ctx = music.ctx || new AC();
        if (music.ctx.state === 'suspended') music.ctx.resume().catch(() => {});
        // (the last listening line is let go first: "playing" comes after every seek, stall and song change, and each
        // used to leave another copy of the player's sound open for as long as the page lived)
        if (music.stream) { try { music.stream.getTracks().forEach((t) => t.stop()); } catch (e) {} music.stream = null; }
        const stream = audio.captureStream();
        if (!stream.getAudioTracks().length) return;
        music.stream = stream;
        if (music.src) { try { music.src.disconnect(); } catch (e) {} }
        music.an = music.an || Object.assign(music.ctx.createAnalyser(), { fftSize: 512, smoothingTimeConstant: 0.5 });
        music.src = music.ctx.createMediaStreamSource(stream);
        music.src.connect(music.an);   // analyser only: nothing is sent to the speakers from here
        music.buf = music.buf || new Uint8Array(music.an.frequencyBinCount);
      } catch (e) { music.an = null; }
    }
    function levels(t) {
      if (music.an && music.buf) {
        music.an.getByteFrequencyData(music.buf);
        const hz = music.ctx.sampleRate / 2 / music.buf.length, band = (lo, hi) => { let a = 0, n = 0; for (let i = Math.max(1, Math.floor(lo / hz)); i <= Math.min(music.buf.length - 1, Math.ceil(hi / hz)); i++) { a += music.buf[i]; n++; } return n ? a / n : 0; };
        const raw = [band(40, 250), band(250, 2000), band(2000, 8000)];
        if (raw[0] + raw[1] + raw[2] > 0) {
          raw.forEach((v, i) => { music.peak[i] = Math.max(40, music.peak[i] * 0.995, v); music.lv[i] = Math.min(1, Math.pow(v / music.peak[i], 1.6)); });
          return;
        }
      }
      // No real levels: a steady pulse (about 110 beats a minute), each band a little apart.
      for (let i = 0; i < 3; i++) music.lv[i] = 0.35 + 0.35 * Math.pow(0.5 + 0.5 * Math.sin(t / 1000 * Math.PI * 2 * (1.83 / (i + 1)) + i * 1.3), 2);
    }
    if (audio) {
      const sync = () => { const was = music.on; music.on = !audio.paused && !audio.ended; if (music.on && !was) listen(); kick(); };
      ['playing', 'pause', 'ended', 'emptied'].forEach((ev) => audio.addEventListener(ev, () => { if (ev === 'playing') { music.on = false; } sync(); }));
    }

    // ── stop motion at rest: 8 frames a second ("on threes") ──
    let raf = 0, lastT = 0, shake = 0;
    // At rest the sky is stop motion (8 drawings a second, a pixel of jitter). While a song plays the
    // dance itself is smooth: every screen frame, one steady speed for everyone, no jitter and no
    // stepped turns or sizes. Only the chalk line still boils at its 8 a second.
    // ── a full sky for the turn ──
    // At rest every star sits in open space. Once the sky turns, a star is only seen while it is over open
    // space, so most of them would be hidden behind the page most of the time and the sky would look thin.
    // So for the turn the rest of the sky is filled in too: extra stars are scattered, at the same density,
    // over the parts of the screen that are NOT open (they start out hidden, behind the page). As the sky
    // wheels round, stars leaving open space are replaced by these coming into it, and about as many are in
    // view at any moment as when the sky is still. They are removed when the song pauses.
    let extra = [];
    function emptySky() { for (const o of extra) o.el.remove(); extra = []; }
    function fillSky(vh) {
      emptySky();
      const map = flock.map; if (!map) return;
      const W = doc.documentElement.clientWidth, mx = W / 2, my = flock.sy0 + vh / 2, reach = Math.hypot(W, vh) / 2 + 110;
      const s = Math.max(0.7, Math.min(1.05, innerWidth / 1300));
      const here = placed.filter((o) => Math.hypot(o.cx - mx, o.cy - my) < reach);
      // how many are on the screen while the sky is still: the number to keep in view as it turns
      // (and never more than the screen can carry: about one to every 300 x 300 pixels)
      flock.target = Math.min(placed.filter((o) => o.cx > 0 && o.cx < W && o.cy > flock.sy0 && o.cy < flock.sy0 + vh).length + 1, Math.max(3, Math.round(W * vh / 90000)));
      if (!here.length) return;
      const pick = () => { const a = Math.random() * TAU, r = Math.sqrt(Math.random()) * reach; return [mx + Math.cos(a) * r, my + Math.sin(a) * r]; };
      const clear = (x, y, R) => map.free(x - R, y - R, x + R, y + R);
      let open = 0; const N = 500;
      for (let i = 0; i < N; i++) { const [x, y] = pick(); if (clear(x, y, 16)) open++; }
      const share = Math.max(0.04, open / N);                        // how much of this part of the sky is open space
      // (x3.4: a passing star needs clear room all round it and a moment to fade in, so fewer of them show than a plain count suggests)
      const want = Math.min(340, Math.round(here.length * (1 - share) / share * 3.4));
      const taken = here.map((o) => [o.cx, o.cy, o.R]);
      for (let k = 0, tries = 0; k < want && tries < want * 40; tries++) {
        const cls = Math.random() < 0.13 ? 0 : Math.random() < 0.42 ? 1 : 2, [lo, hi] = SIZES[cls];
        const size = (lo + Math.random() * (hi - lo)) * s, R = size / 2, [x, y] = pick();
        if (clear(x, y, R)) continue;                               // open space already has its stars
        if (taken.some(([tx, ty, tR]) => Math.hypot(tx - x, ty - y) < R + tR + Math.min(R, tR) * 1.4 + 18)) continue;   // (as far apart as resting stars are kept: owner, 2026-11-28, "the stars appear overlapping each other" - while a song played the turning sky's extra stars could sit almost touching another)
        const base = Math.floor((Math.random() - 0.5) * 50), el = doc.createElement('i');
        el.className = 'chalk-star';
        el.style.cssText = `left:${(x - R).toFixed(1)}px;top:${(y - R).toFixed(1)}px;width:${size.toFixed(1)}px;height:${size.toFixed(1)}px;opacity:0;transform:rotate(${base}deg);background-color:${COLORS[Math.floor(Math.random() * COLORS.length)]}`;
        layer.append(el);
        const o = { el, extra: true, d: Math.floor(Math.random() * DESIGNS), cls, cx: x, cy: y, R, base, spin: 0, ph: Math.random() * 6, f: 0, look: 0 };
        setFrame(o); extra.push(o); taken.push([x, y, R]); k++;
      }
    }

    let drawT = 0, boilT = 0;
    function draw(t = performance.now()) {
      const vh = view.vh, sy = view.sy, moving = fxOn(); musicLive = music.on || music.amp > 0;   // (remembered values: see `view`)
      const dt = Math.min(60, Math.max(0, t - drawT)) / 1000; drawT = t;
      const ease = (ms) => 1 - Math.exp(-dt * 1000 / ms);
      music.amp += ((music.on && moving ? 1 : 0) - music.amp) * ease(450); if (music.amp < 0.004) music.amp = 0;
      if (music.amp) { levels(t); for (let i = 0; i < 3; i++) music.sm[i] += (music.lv[i] - music.sm[i]) * ease(320); }
      // The turn of the sky. Playing: a slow steady pace. Paused: fade out, square up, fade back in.
      // While it turns the sky is pinned to the screen (the page scrolls over it, like a fixed backdrop),
      // so scrolling never pushes the stars about; at rest it is part of the page again.
      const pin = (on) => { if (flock.pinned === on) return; flock.pinned = on; layer.style.position = on ? 'fixed' : ''; layer.style.top = on ? -flock.sy0 + 'px' : ''; if (on) fillSky(vh); else emptySky(); };
      if (!moving) { flock.turn = 0; flock.reset = 0; layer.style.opacity = ''; pin(false); emptySky(); }
      else if (music.on) { if (!flock.turn) { flock.sy0 = sy; pin(true); } const step = dt * 0.085 * (0.9 + 0.25 * music.sm[0]); flock.turn += step; skyTurn += step; if (flock.reset) { flock.reset = 0; layer.style.opacity = ''; } }
      else if (flock.turn) { if (!flock.reset) { flock.reset = t; layer.style.opacity = '0'; } else if (t - flock.reset > 430) { for (const o of placed) o.look = 0; flock.turn = 0; flock.reset = 0; pin(false); layer.style.opacity = ''; } }
      const turn = flock.turn, dance = music.amp > 0 || turn !== 0, sy0 = flock.pinned ? flock.sy0 : sy;
      const boil = !dance || t - boilT >= 118; if (boil) boilT = t;
      const W = view.w, mx = W / 2, my = vh / 2, cs = Math.cos(turn), sn = Math.sin(turn), cs2 = Math.cos(turn + 0.05), sn2 = Math.sin(turn + 0.05);
      const reach = Math.hypot(W, vh) / 2 + 110;   // stars this near the middle of the screen (when the song started) are the turning sky; it ends beyond the screen's corners
      let seen = 0; const vis = [], apart = Math.max(48, Math.min(78, W * 0.054));
      for (const list of [placed, extra]) for (const o of list) {
        if (turn === 0) { if (o.cv) { o.cv = 0; o.el.style.visibility = ''; } if (o.wc) { o.wc = 0; o.el.style.willChange = ''; } }   // (the sky has stopped: nothing stays switched off)
        // Where it sits on the screen: fixed while the sky is pinned, moving with the page otherwise.
        const vy = o.cy - sy0, dx = o.cx - mx, dy = vy - my, turning = turn !== 0 && dx * dx + dy * dy < reach * reach;
        if ((vy < -500 || vy > vh + 500) && !turning) { if (o.el.style.opacity) { o.el.style.opacity = ''; o.el.style.transform = `rotate(${o.base}deg)`; } continue; }
        if (!moving) { if (o.el.style.opacity) o.el.style.opacity = ''; o.f = 0; setFrame(o); o.el.style.transform = `rotate(${o.base}deg)`; continue; }
        // The line boils: the next of its three drawings, never the same twice running.
        if (boil && o.el.style.opacity !== '0') { o.f = (o.f + 1 + Math.floor(rnd() * (FRAMES - 1))) % FRAMES; setFrame(o); }   // (a hidden star is not redrawn)
        if (!dance) {
          if (o.el.style.opacity) o.el.style.opacity = '';
          // A pixel of jitter every frame, more when a fast scroll knocks it.
          const jx = Math.round((rnd() - 0.5) * (1.6 + shake)), jy = Math.round((rnd() - 0.5) * (1.6 + shake));
          const rot = o.base + snap(sy * o.spin, 15) + (shake > 2 ? Math.round((rnd() - 0.5) * shake * 2) : 0);
          o.el.style.transform = `translate(${jx}px,${jy}px) rotate(${rot}deg) scale(${snap(1 + Math.sin(sy * 0.006 + o.ph) * 0.1, 0.05)})`;
          continue;
        }
        const rot0 = o.base + snap(sy0 * o.spin, 15);   // (no scroll clicks or swells while the sky turns)
        let ox = 0, oy = 0, show = true, under = false;
        if (turning) {
          // A hidden star that was looked at a moment ago and had no reason to come out is not looked at again on
          // every frame (there are some three hundred of them): it waits about a fifth of a second. See o.look below.
          // (and one still fading out keeps turning with the sky until it has gone: frozen mid-fade, the others slid right over
          // it - owner, 2026-11-28, "the stars appear overlapping each other")
          const fading = t - (o.hidT || 0) < 520;
          if (o.el.style.opacity === '0' && !fading && turn < (o.look || 0)) continue;
          const px = mx + dx * cs - dy * sn, py = my + dx * sn + dy * cs, h = o.R * 1.15 + 3;
          ox = px - o.cx; oy = py - vy;
          // Only ever seen in open space (px, py are on the screen; the map is of the page, so add the scroll).
          // It also looks half a second ahead along its path, so it has finished fading before it reaches anything.
          const ax = mx + dx * cs2 - dy * sn2, ay = my + dx * sn2 + dy * cs2;
          const hid = o.el.style.opacity === '0', onScreen = px > -40 && px < W + 40 && py > -40 && py < vh + 40;
          // (no map for a moment while the page is re-measured: stay as it is)
          show = !flock.map ? !hid : onScreen && flock.map.pass(px - h, py + sy - h, px + h, py + sy + h) && flock.map.pass(ax - h, ay + sy - h, ax + h, ay + sy + h);
          // (one wholly behind a picture is out, but nobody sees it: it hardly counts)
          const cov = show && flock.map && flock.map.under(px - h, py + sy - h, px + h, py + sy + h), w = cov ? 0.15 : 1; under = !!cov;
          // The cap: one about to come out from behind a picture while the sky is already full fades first, unseen.
          if (cov && !hid && Math.max(seen, flock.seen) >= flock.target && !flock.map.under(ax - h, ay + sy - h, ax + h, ay + sy + h)) { show = false; o.look = turn + 0.06; }
          if (show && !hid) { seen += w; vis.push(o); }
          // A hidden star only comes out when a long clear run lies ahead of it (about three seconds of
          // turning), so none blinks on and off again through a small gap in the page. Looked up now and then.
          // And only while fewer are in view than when the sky is still, so it is never busier than at rest.
          if (show && flock.map && hid) {
            // Nor beside a star that is already out (the sky turns as one piece, so two that start apart stay apart): no clusters.
            if (turn < (o.look || 0) || flock.seen >= flock.target || flock.vis.some((v) => v !== o && Math.hypot(v.cx - o.cx, v.cy - o.cy) < Math.max(apart, v.R + o.R + Math.min(v.R, o.R) * 1.4 + 12))) show = false;
            else {
              const r = Math.hypot(dx, dy), n = Math.max(3, Math.min(24, Math.ceil(r * RUN / (h * 1.5))));
              for (let i = 1; i <= n && show; i++) {
                const a = turn + RUN * i / n, c = Math.cos(a), d = Math.sin(a), qx = mx + dx * c - dy * d, qy = my + dx * d + dy * c;
                show = qx > -40 && qx < W + 40 && qy > -40 && qy < vh + 40 && flock.map.pass(qx - h, qy + sy - h, qx + h, qy + sy + h);
              }
              if (!show) o.look = turn + 0.02 + Math.random() * 0.01; else { flock.seen += w; seen += w; vis.push(o); flock.vis.push(o); }
            }
          }
        }
        if (turning && !show && flock.map && o.el.style.opacity === '0') o.look = Math.max(o.look || 0, turn + 0.012 + Math.random() * 0.008);   // still hidden: look again shortly, not next frame
        if (o.extra && !turning) show = false;
        const want = show ? '' : '0', was = o.el.style.opacity; if (was !== want) { o.el.style.opacity = want; if (want) o.hidT = t; }
        // A star that is out and travelling gets a layer of its own for as long as it travels, so the graphics card
        // slides it along without the page being redrawn round it on every frame. Given back when it hides or stops.
        const lift = turning && show && !under;
        if (lift !== !!o.wc) { o.wc = lift ? 1 : 0; o.el.style.willChange = lift ? 'transform' : ''; }
        // A star wholly behind a picture is switched off (not drawn at all) and left where it is: moving something
        // nobody can see was half of all the work done on each frame. It is put back in place before it shows again.
        if (show && under) { if (!o.cv) { o.cv = 1; o.el.style.visibility = 'hidden'; } continue; }
        if (o.cv) { o.cv = 0; o.el.style.visibility = ''; }
        if (!show && was === '0' && t - (o.hidT || 0) >= 520) continue;   // out of sight (and done fading): nothing to move
        const sc = 1 + Math.sin(sy0 * 0.006 + o.ph) * 0.1 * (1 - music.amp) + music.amp * music.sm[o.cls] * 0.07;
        o.ox = ox; o.oy = oy;   // (how far the turning sky has carried it from its resting place: read by the black hole, below)
        o.el.style.transform = `translate(${ox.toFixed(2)}px,${oy.toFixed(2)}px) rotate(${(rot0 + (turning ? turn * 57.2958 : 0)).toFixed(2)}deg) scale(${sc.toFixed(3)})`;
      }
      flock.seen = seen; flock.vis = vis;
    }
    // Runs while effects are on and the page is visible (requestAnimationFrame
    // stops in background tabs); only the stars on screen are touched.
    function loop(t) {
      raf = 0;
      if (!fxOn()) { draw(t); return; }
      const nap = (ms) => { raf = -1; setTimeout(() => { raf = requestAnimationFrame(loop); }, ms); };   // sleep, then one frame (see the haze's loop for why)
      if (veiled()) { drawT = t; nap(200); return; }   // covered by the player: hold still (drawT kept current so nothing jumps on return)
      if (music.on || music.amp || flock.turn) { draw(t); raf = requestAnimationFrame(loop); return; }   // dancing: every frame
      if (t - lastT >= 60 && !(window._glidesOn > 0 && performance.now() - (window._glideT || 0) < 1500)) { lastT = t; draw(t); }                                                    // at rest: on threes (about 8 a second)
      // (not while a card glides open or shut on the page: each new drawing of the line re-rasterised the whole star layer on the graphics
      // card, about half of its work while an album, its lyrics or a section moved, and the glide dropped frames on a 1920px window. The
      // stars stay exactly where they are; only their wobble waits, half a second at most. Owner, 2026-12-17: "polish" the music cards.)
      nap(toBeat());
    }
    const kick = () => { if (!raf) raf = requestAnimationFrame(loop); };
    addEventListener('scroll', kick, { passive: true });
    // Width changed: re-place from scratch. Only the height: stars follow
    // their sections now, and a repair runs once scrolling has stopped.
    let lt = 0, lastW = 0, lastH = 0;
    const scheduleRepair = () => { clearTimeout(rt); rt = setTimeout(repair, 900); };
    addEventListener('scroll', () => { if (rt) scheduleRepair(); }, { passive: true });
    const settle = () => {
      // The page's own height: measured with the star layer collapsed, so a
      // page that shrinks (lyrics closed) is noticed and the layer shrinks too.
      const keep = layer.style.height; layer.style.height = '0px';
      const w = doc.documentElement.clientWidth, h = doc.documentElement.scrollHeight;
      layer.style.height = keep; measureView();
      if (w !== lastW) { lastW = w; lastH = h; clearTimeout(rt); rt = 0; layout(); kick(); return; }
      if (Math.abs(h - lastH) < 2) return;
      if (h > lastH) grew = true;
      lastH = h; follow(true); scheduleRepair();
    };
    // (not in the middle of a card's glide: measuring the page's height lays the whole page out, 10-30ms in the glide's first frames on a
    // phone. It waits for the glide to end; the stars stay where they are meanwhile. Owner, 2026-12-17: "attack this problem more aggressively")
    const settleWhenStill = () => { if (window._glidesOn > 0 && performance.now() - (window._glideT || 0) < 1500) { lt = setTimeout(settleWhenStill, 120); return; } settle(); };
    const relayout = () => { clearTimeout(lt); lt = setTimeout(settleWhenStill, 120); };
    // The first sky is placed right now, as the script starts (owner, 2026-12-02: "i want the stars to pop up just as
    // instantly as the falling confetti"): it used to wait for the browser's first report of the page's size and 120 ms
    // more. Later changes of the page still go through relayout, which waits for them to stop.
    settle();
    // (owner, 2026-12-04, a screenshot of bare page showing under the footer: "dont allow the footer to ever do this". The
    // stars' layer is as tall as the page was when it was last measured, and it is part of what the browser counts as the
    // page's length: when the page got shorter - a card or tracklist shutting - the layer stayed long until the page had
    // been still for 120 ms, and all that time the page ran on, empty, past the footer. Now the layer is cut back to the
    // page's own length in the very frame the page shortens, before anything is painted: the footer is always the end.)
    const trim = (es) => { const e = es && es[0], bh = Math.ceil((e && e.borderBoxSize && e.borderBoxSize[0] ? e.borderBoxSize[0].blockSize : 0) || doc.body.offsetHeight);
      if (bh > 0 && parseFloat(layer.style.height) > bh) layer.style.height = bh + 'px'; };
    if ('ResizeObserver' in window) // (owner, later that day, the same bare strip after closing the music player at the foot of the page: "it takes a long
    // time to update but eventually does correct itself". The room the page keeps for the player is padding under its
    // contents, and the watcher was only told when the contents changed size - taking the padding away told it nothing,
    // so the layer stayed 68px too long until something else moved. It now watches the page's whole box, padding included.)
    new ResizeObserver((es) => { trim(es); relayout(); }).observe(doc.body, { box: 'border-box' });   // (older Safari has none: the resize listener below still covers window changes)
    addEventListener('resize', relayout, { passive: true });
    (doc.fonts?.ready || Promise.resolve()).then(() => setTimeout(relayout, 300));
    // For the black hole behind the About photos (the orbit script in the page): the stars there are, and where on the
    // page each one is right now (its resting place, or wherever the turning sky has carried it while a song plays).
    // The black hole only ever changes a star's colour; nothing here lets it move one.
    window.psySky = {
      colors: COLORS,
      haze: field.cv, stir: () => field.wake(),   // (the haze's own small picture, and a nudge for it to redraw)
      stars: () => (extra.length ? placed.concat(extra) : placed),
      at: (o, sy) => (flock.pinned ? [o.cx + (o.ox || 0), o.cy - flock.sy0 + (o.oy || 0) + sy] : [o.cx, o.cy]),
      out: (o) => o.el.style.opacity !== '0' && !o.cv,
    };
    return { redraw: () => { draw(); kick(); } };
  })();

  // Settings for the footer's settings panel (kinetic.js picks these up).
  window.kineticItems = () => [
    { group: 'Settings', label: 'Effects', on: fxPref, title: fxPref ? 'Turn effects off' : 'Turn effects on', sub: 'Haze, stars, photo shuffles, confetti and fireworks', run: () => { fxPref = !fxPref; store.set('psy-fx', fxPref ? 'on' : 'off'); syncFx(); announce(`Effects ${fxPref ? 'on' : 'off'}`); } },
  ];

  syncFx();
  }
})();
