"""Tidy the sing-along timings in Video Files/Captions/*.words.json (owner, 2026-11-28: "keep polishing the word tracking and
syllable tracking and sentence tracking"). Safe to rerun:
  - a one-syllable word is one bounce: pieces the splitter made of it ("y|ou", "y|our", "re|al") are joined;
  - two bounces closer than MIN_GAP inside a word are one (no eye can follow a hop that quick);
  - a line ends before the next begins, and no word in it runs past that.
  python3 scripts/clean_captions.py"""
import json, glob, os, re
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
MIN_GAP = .07

def syllables(word):
    s = re.sub(r'[^a-z]', '', word.lower())
    if s.startswith('y'): s = '_' + s[1:]
    g = len(re.findall(r'[aeiouy]+', s))
    if g > 1 and s.endswith('e') and not s.endswith('le') and not re.search(r'[aeiouy]e$', s): g -= 1
    return max(1, g)

for f in sorted(glob.glob(os.path.join(ROOT, 'Video Files', 'Captions', '*.words.json'))):
    d = json.load(open(f, encoding='utf-8')); n_join = n_fast = n_line = 0
    for l in d['lines']:
        for w in l['w']:
            if len(w) < 5 or not w[4] or len(w[4]) < 2: continue
            ps = w[4]
            if syllables(w[0]) <= 1:
                w[4] = [[w[0], ps[0][1]]]; n_join += 1; continue
            out = [list(ps[0])]
            for p in ps[1:]:
                if p[1] - out[-1][1] < MIN_GAP: out[-1][0] += p[0]; n_fast += 1
                else: out.append(list(p))
            w[4] = out if len(out) > 1 else [[w[0], ps[0][1]]]
            assert ''.join(p[0] for p in w[4]) == w[0], w
    L = d['lines']
    for a, b in zip(L, L[1:]):
        cut = b['s'] - .02
        if a['e'] > cut:
            a['e'] = round(cut, 3); n_line += 1
            for w in a['w']:
                if w[2] > cut: w[2] = round(max(w[1] + .02, cut), 3)
    json.dump(d, open(f, 'w', encoding='utf-8'), ensure_ascii=False)
    print(f'{os.path.basename(f)}: {n_join} one-syllable words joined, {n_fast} too-quick pieces joined, {n_line} line ends trimmed')
