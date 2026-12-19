# ashstu.art — maintenance rules (pass/fail)
1. Build `python3 build-fast.py && python3 scripts/prerender.py`; `git add -A` and every new hashed file (styles, main, kinetic, psyche, kit, fit .js, data.*.json, lyrics-ld.*.json) is staged, or FAIL.
2. `python3 scripts/stress.py` prints PASS for all 12 checks (errors, layout 320-2560px and resized, hammer incl. reduced motion, network/slow phone, inputs, keys, links, media, storage, failures, flows, bounce: no Listen-on or button row reverses or moves after a glide, at 1x and 4x CPU) before every push; a new bug class gets a check there first, or FAIL.
3. `python3 scripts/visual_gate.py check <dir outside repo>` passes (record before, check after; only intended changes differ), or FAIL.
4. Built CSS grows > 2 KB without a new feature, or JS > 5 KB, = FAIL. Measure live (ashstu.art), not the local server.
5. No new `!important`, no specificity boosters (`:not(#…)`, repeated ids/classes), no new cascade layers, no new `<style>` in the head.
6. Fix a rule where it lives; never append an override for a rule you could edit.
7. Motion runs on transform/opacity through the browser; no per-frame JS scrolling. Judge motion as an iPhone would.
8. Phone (slow 4G, 4x CPU): LCP <= 2.5 s, CLS <= 0.05, or FAIL; the home photo is the first image on the line - nothing on the first screen fetches what it never shows (hidden layers, unused preloads). Check at 390x844 and 1920x925, and after resizing a window.
9. Every image has alt; every control shows a picture and a word and has a name; phone targets >= 44px; a press made before the scripts are ready is held and made once they are; an effect that lays a copy over a control removes it even when pressed again mid-effect.
10. Owner decisions live in DECISIONS.md; never reverse one without asking. Copy, colours, fonts, stars, creative direction: owner only.
11. No test output, screenshots or logs in the repo (GitHub Pages publishes every tracked file).
12. Push every verified change live; confirm the live site serves the new build.
