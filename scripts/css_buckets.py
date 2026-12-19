#!/usr/bin/env python3
"""Selectors the browser can file under a class (owner, 2026-12-01: "optimize the runtime ... absolute peak performance").

A browser does not try every rule on every element: it files each rule under the id, class or tag its selector ENDS in,
and for an element only looks at the rules filed under that element's own id, classes and tag. A selector that ends in
a list - `:root.psy :is(.f-btn, .rel-btn, .vid-yt)` - names no single class, so Chrome files it under "anything" and
tries it on every element of the page, every time styles are worked out. The stylesheets hold some 480 such selectors;
measured, they were about half of all the time the page spends working out styles (a full restyle of the home page:
44 ms before, 22 ms after, same computer).

This step writes each of them once per ending, with the ending said first in a `:where()`:

    :root.psy :is(.f-btn, .rel-btn)            ->   :root.psy :where(.f-btn):is(.f-btn, .rel-btn),
                                                    :root.psy :where(.rel-btn):is(.f-btn, .rel-btn)

Why nothing can look different: an element that matches the list matches one of its entries, so it carries that entry's
ending and matches the new selector written for it; and nothing new can match, since the whole list is still there.
`:where()` counts for nothing in a selector's weight, and the list is kept whole, so each new selector weighs exactly
what the old one did. (Checked as well: every element's computed styles, before and after, at phone, tablet and desktop.)

A selector that already ends in a class, an id or a tag is left as it is, and so is a list with an entry that ends in
none of those (`*`, an attribute alone). Run on the minified stylesheet, after the cascade layers (build-fast.py); the
sources are not changed. The critical CSS is copied out of the finished stylesheet, so it has the same selectors.

Each copy carries only the entries of the list that end in its own key (2026-12-11, "start the stylesheet shrinking project"):
the copies were each written with the WHOLE list, so a list of 40 buttons was written 40 times over - the size grew with the
square of the list, about half of the 1.5 MB stylesheet. An element matching the list matches some entry, and the copy for
that entry's key now holds it, so the same elements match. What :is() weighs is the weight of its heaviest entry, whichever
matched; the copy keeps exactly that weight with a padding that matches every element: ":not(#_)" per id, ":not(._)" per
class, ":not(_)" per tag (no element has the id or class "_" or is named "_"). And a run of class paddings
":not(._):not(._)" is written ":not(._._)", which weighs the same.
"""
import re
from css_layers import _skip_string, _match_close, _split_top

_NAME = re.compile(r'[\w-]')
_LEGACY_PE = re.compile(r':(before|after|first-line|first-letter)(?![\w-])')
_LIST = re.compile(r':(?:is|where)\(')


def _last_compound(sel):
    """Where the last compound of a selector starts (just past its last top-level combinator)."""
    i, n, start = 0, len(sel), 0
    while i < n:
        ch = sel[i]
        if ch == '\\': i += 2; continue
        if ch in '"\'': i = _skip_string(sel, i); continue
        if ch in '([': i = _match_close(sel, i); continue
        if ch in ' >+~': start = i + 1
        i += 1
    return start


def _ident_end(s, j):
    n = len(s)
    while j < n and (s[j] == '\\' or _NAME.match(s[j]) or ord(s[j]) > 127): j += 2 if s[j] == '\\' else 1
    return j


def _parts(comp):
    """A compound as its simple selectors: [(kind, text)], kind one of tag, univ, id, class, attr, pseudo, pe (a
    pseudo-element and all that follows it). None if it cannot be read."""
    out, i, n = [], 0, len(comp)
    while i < n:
        ch = comp[i]
        if comp.startswith('::', i) or (ch == ':' and _LEGACY_PE.match(comp[i:])): out.append(('pe', comp[i:])); break
        if ch == '[':
            j = _match_close(comp, i); out.append(('attr', comp[i:j])); i = j; continue
        if ch in '.#:':
            j = _ident_end(comp, i + 1)
            if j == i + 1: return None
            if ch == ':' and j < n and comp[j] == '(': j = _match_close(comp, j)
            out.append(({'.': 'class', '#': 'id', ':': 'pseudo'}[ch], comp[i:j])); i = j; continue
        if ch == '*': out.append(('univ', '*')); i += 1; continue
        j = _ident_end(comp, i)
        if j == i: return None
        out.append(('tag', comp[i:j])); i = j
    return out


def _key(sel):
    """What a browser files a selector under: its last compound's id, else class, else (through a one-entry :is()) the
    same of that entry, else its tag. None if it has none. ("#_" is the boosters' made-up id: never an element's.)"""
    sel = sel.strip()
    ps = _parts(sel[_last_compound(sel):])
    if ps is None: return None
    for kind in ('id', 'class'):
        for k, t in ps:
            if k == kind and t != '#_': return t
    for k, t in ps:
        if k == 'pseudo' and _LIST.match(t):
            inner = _split_top(t[t.index('(') + 1:-1], ',')
            if len(inner) == 1:
                kk = _key(inner[0])
                if kk and kk[0] in '.#': return kk
    for k, t in ps:
        if k == 'tag': return t
    return None


_PE_NAMES = ('before', 'after', 'first-line', 'first-letter')


def specificity(sel):
    """A selector's weight as (ids, classes, tags), as Selectors 4 counts it."""
    a = b = c = 0
    i, n = 0, len(sel)
    while i < n:
        ch = sel[i]
        if ch == '\\' or _NAME.match(ch) or ord(ch) > 127:
            j = _ident_end(sel, i); c += 1; i = max(j, i + 1); continue          # a tag
        if ch == '#': i = _ident_end(sel, i + 1); a += 1; continue
        if ch == '.': i = _ident_end(sel, i + 1); b += 1; continue
        if ch == '[': i = _match_close(sel, i); b += 1; continue
        if ch == ':':
            pe = sel.startswith('::', i)
            k = i + 2 if pe else i + 1
            j = _ident_end(sel, k); name = sel[k:j].lower()
            arg = None
            if j < n and sel[j] == '(':
                e = _match_close(sel, j); arg = sel[j + 1:e - 1]; j = e
            if pe or name in _PE_NAMES: c += 1
            elif name in ('is', 'not', 'has', 'matches'):
                m = max(specificity(x) for x in _split_top(arg, ','))
                a += m[0]; b += m[1]; c += m[2]
            elif name == 'where': pass
            elif name in ('nth-child', 'nth-last-child') and arg and re.search(r'\sof\s', arg):
                m = max(specificity(x) for x in _split_top(arg[re.search(r'\sof\s', arg).end():], ','))
                a += m[0]; b += m[1] + 1; c += m[2]
            else: b += 1
            i = j; continue
        i += 1                                                                   # *, combinators, spaces
    return (a, b, c)


def _pad(w):
    """Selectors that match every element and weigh exactly w."""
    a, b, c = w
    return ((':not(' + '#_' * a + ')') if a else '') + ((':not(' + '._' * b + ')') if b else '') + ((':not(' + ' '.join(['_'] * c) + ')') if c else '')


def _keys(sel):
    """Every key an element matching sel must carry one of: [its own key], or through a list in its last compound the
    keys of all that list's entries. None if some element could match without any."""
    k = _key(sel)
    if k: return [k]
    sel = sel.strip()
    ps = _parts(sel[_last_compound(sel):])
    if ps is None: return None
    for kind, t in ps:
        if kind == 'pseudo' and t.startswith(':is(') or kind == 'pseudo' and t.startswith(':where('):
            out = []
            for a in _split_top(t[t.index('(') + 1:-1], ','):
                ks = _keys(a)
                if not ks: out = None; break
                for x in ks:
                    if x not in out: out.append(x)
            if out: return out
    return None


def bucket_selector(sel):
    """One selector -> the selectors to write in its place (itself, unless it ends in a list)."""
    st = _last_compound(sel)
    ps = _parts(sel[st:])
    if ps is None: return [sel]
    if any((k in ('id', 'class') and t != '#_') or k == 'tag' for k, t in ps): return [sel]   # filed already
    for idx, (k, t) in enumerate(ps):
        if k == 'pseudo' and _LIST.match(t):
            args = _split_top(t[t.index('(') + 1:-1], ',')
            if len(args) < 2: return [sel]                 # one entry: the browser files it by that entry
            keys, akeys = [], []
            for a in args:
                ks = _keys(a)
                if not ks: return [sel]                    # an entry with no ending to file under: leave the rule be
                akeys.append(ks)
                for kk in ks:
                    if kk not in keys: keys.append(kk)
            head = sel[:st] + ''.join(x for _, x in ps[:idx])
            rest = ''.join(x for _, x in ps[idx + 1:])
            if re.search(r'-(?:moz|ms|o)-', t):             # an entry Chrome may drop as unknown: its weight is not known here
                return [head + ':where(' + kk + ')' + t + rest for kk in keys]
            pad = _pad(max(specificity(a) for a in args)) if t.startswith(':is(') else ''
            out = []
            for kk in keys:
                mine = [a.strip() for a, ks in zip(args, akeys) if kk in ks]
                body = '' if mine == [kk] else ':where(' + ','.join(mine) + ')'
                # (2026-12-18, "500x": an entry that is just an id or a class is written as itself, padded only by the weight it lacks -
                # `#a:not(#_)`-style padding stays, the key is no longer hidden in :where(). The same elements, the same weight; but under
                # a :has() a key inside :where() is one the browser cannot use, and `.mp-bar:has(..) > .mp-actions > :where(#lb-yt):not(#_)`
                # made any element added inside an album restyle the whole album, 635 parts.)
                if t.startswith(':is(') and mine == [kk] and (re.fullmatch(r'[#.][\w-]+', kk) or (re.fullmatch(r'[a-z][\w-]*', kk) and (not head or head[-1] in ' >+~('))):   # (a tag only where it can lead its compound)
                    top = max(specificity(a) for a in args); d = tuple(x - y for x, y in zip(top, specificity(kk)))
                    if min(d) >= 0: out.append(head + kk + _pad(d) + rest); continue
                out.append(head + ':where(' + kk + ')' + body + pad + rest)
            return out
    return [sel]


def _insert_pad(sel, pad):
    """sel with pad added to its last compound, before a pseudo-element if it has one."""
    if not pad: return sel
    st = _last_compound(sel); ps = _parts(sel[st:])
    if ps and ps[-1][0] == 'pe': return sel[:st] + ''.join(x for _, x in ps[:-1]) + pad + ps[-1][1]
    return sel + pad


_ROOT_PREFIX = re.compile(r'\A(?::root(?:\.[\w-]+)*\s+)?')


def expand_ancestor_list(sel):
    """`:root.psy :is(.a .b, .c) *` -> `:root.psy .a .b *, :root.psy .c *` (same weight, padded as above). A rule that
    ends in "any element" is tried on every element; the browser can turn most away at once by the classes it knows an
    element's ancestors carry - but it cannot read them out of a list. Only a list standing alone right after :root
    (or at the start) is opened: there "inside one of these" and "inside this one" mean the same, the root being above
    every entry. [sel] when it does not apply."""
    m = _ROOT_PREFIX.match(sel); head = m.group(0); i = len(head)
    if not sel.startswith(':is(', i): return [sel]
    e = _match_close(sel, i + 3)
    if e >= len(sel) or sel[e] not in ' >+~': return [sel]          # the list must be a compound of its own
    args = [a.strip() for a in _split_top(sel[i + 4:e - 1], ',')]
    if len(args) < 2 or any(re.search(r':root|\bhtml\b|&|-(?:moz|ms|o)-', a) for a in args): return [sel]
    rest = sel[e:]
    top = max(specificity(a) for a in args)
    out = []
    for a in args:
        w = specificity(a); d = tuple(x - y for x, y in zip(top, w))
        if min(d) < 0: out.append(_insert_pad(head + ':where(' + a + ')' + rest, _pad(top)))
        else: out.append(_insert_pad(head + a + rest, _pad(d)))
    return out


_GUARD = ':where(:root:not(.touch) *)'


def hoist_touch_guard(sel):
    """(2026-12-18, "500x") A mouse-only guard written inside :has() - `X:has(.b:hover:where(:root:not(.touch) *))` - is said once, outside:
    `:where(:root:not(.touch)) X:has(.b:hover)`. The same elements match (the guard is about the page's root either way) and :where() weighs
    nothing, so nothing in the cascade moves. Why: with the `*` inside :has(), the browser could not tell what an element added inside the
    card might change, and restyled the whole album each time - a song row's colour layer added as an album opened cost a slow phone 85ms.
    Only where every choice in the :has() carries the guard, and none is a focus state (those must still work on a touch screen)."""
    if ':has(' not in sel or _GUARD not in sel: return sel
    out, i, moved = '', 0, False
    while True:
        j = sel.find(':has(', i)
        if j < 0: out += sel[i:]; break
        k = _match_close(sel, j + 4)
        arg = sel[j + 5:k - 1]
        parts = _split_top(arg, ',')
        if ':focus' not in arg and parts and all(_GUARD in x for x in parts):
            out += sel[i:j] + ':has(' + arg.replace(_GUARD, '') + ')'; moved = True
        else:
            out += sel[i:k]
        i = k
    if not moved: return sel
    if out.startswith(':root'): return ':root:where(:not(.touch))' + out[5:]
    if re.match(r'html(?![\w-])', out): return 'html:where(:not(.touch))' + out[4:]
    return ':where(:root:not(.touch)) ' + out


def split_hover_focus(sel):
    """`X:has(A:is(:hover<guard>,:focus-visible))` -> the same selector twice, once with `A:focus-visible`, once with `A:hover<guard>` (whose
    guard hoist_touch_guard then says outside). An element matches the pair exactly when it matched the one; both choices weigh the same
    (a class's worth), so each copy weighs what the original did. (2026-12-18: the `*` of the guard left inside :has() made any element added
    to an album restyle the whole album.)"""
    pat = ':is(:hover' + _GUARD + ',:focus-visible)'
    if ':has(' not in sel or pat not in sel: return [sel]
    return [sel.replace(pat, ':focus-visible', 1), sel.replace(pat, ':hover' + _GUARD, 1)]


def bucketize(css):
    """Minified CSS -> the same, with every selector that ends in a list written once per ending."""
    made = [0, 0]

    def walk(i, end):
        res = []
        while i < end:
            j = i
            while j < end and css[j] not in '{;}':
                if css[j] == '\\': j += 2; continue
                if css[j] in '"\'': j = _skip_string(css, j); continue
                if css[j] in '([': j = _match_close(css, j); continue
                j += 1
            if j >= end: res.append(css[i:end]); break
            if css[j] in ';}': res.append(css[i:j + 1]); i = j + 1; continue
            head, close = css[i:j], _match_close(css, j)
            hs = head.strip()
            if hs.startswith('@'):
                name = re.match(r'@([\w-]+)', hs).group(1)
                if name in ('media', 'supports', 'container', 'layer'): res.append(head + '{' + walk(j + 1, close - 1) + '}')
                else: res.append(css[i:close])             # @font-face, @keyframes, @property, @page: no selectors
            else:
                sels = []
                for s in _split_top(head, ','):
                    s = s.strip()
                    if not s: continue
                    for s in split_hover_focus(s):
                        s = hoist_touch_guard(s)
                        new = bucket_selector(s)
                        if new == [s] and _key(s) is None: new = expand_ancestor_list(s)
                        if len(new) > 1: made[0] += 1; made[1] += len(new)
                        sels += new
                res.append(','.join(sels) + css[j:close])
            i = close
        return ''.join(res)

    out = walk(0, len(css))
    out = re.sub(r'(?::not\(\._\)){2,}', lambda m: ':not(' + '._' * (len(m.group(0)) // 8) + ')', out)
    bucketize.last = tuple(made)
    return out


if __name__ == '__main__':
    import sys
    src = open(sys.argv[1]).read()
    out = bucketize(src)
    print(len(src), '->', len(out), 'selectors rewritten: %d, as %d' % bucketize.last)
    if len(sys.argv) > 2: open(sys.argv[2], 'w').write(out)
