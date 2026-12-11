#!/usr/bin/env python3
"""Cascade layers in place of the override boosters (owner, 2026-12-01: "load as fast as physically possible").

The stylesheets settle which rule wins with "boosters": a run of id selectors naming an id no element has,
`:not(#\\##\\#...)`, each one counting as an ID. After a year of rules outbidding each other the runs were up to 584 ids
long, and they were 1.3 MB of the 2.0 MB shipped stylesheet: a phone read all of it before the page could answer a tap.

This step writes the same order of precedence with `@layer` instead. For every selector it counts the IDs it carries
(boosters and real ones - the first figure of its specificity), puts the rule in the layer of that count, and drops the
boosters. Layers are ordered by count, so a rule with more IDs still beats a rule with fewer, whatever else they hold -
exactly what the ID count did. Inside one layer every rule had the SAME ID count, so the rest of the comparison (classes,
elements, then source order) goes on as before; where a layer holds rules with real IDs (#epk ...), its other rules keep
a short booster so the counts stay level there too.

`!important` turns the order of layers round (the EARLIER layer wins), so a rule's important declarations go to a second
set of layers written in the opposite order: i584 ... i0, then n0 ... n584. Important still beats normal, more IDs still
beat fewer in both.

Left outside the layers, as they take no part in this: @font-face, @property, @keyframes, @page.
Inline styles (the style attribute, and what the scripts set) rank against the stylesheet as they always did.

The sources keep their boosters as written: this is a step of the build (build-fast.py), on the minified stylesheet.
Any <style> block on a page that links the stylesheet must go through `layerize_inline` (same layers), and must come
AFTER the stylesheet or the critical CSS (which carry the order of the layers).
"""
import json, os, re

GROUPS = ('media', 'supports', 'container')          # conditional wrappers: kept round their rules, inside the layer
MAP_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'css_layers.json')
# Chrome and Safari count at most 255 IDs in a selector: past that, selectors tie on IDs and the rest of the comparison
# decides. The site was built and checked against that, so the layers stop there too (Firefox, which counted up to 1023
# and so ranked the longest boosters differently, now gets the same order as the others).
ID_CAP = 255
_BOOST_ARG = re.compile(r'(?:#(?:_|\\#|\\9(?![0-9a-fA-F]))+)+\Z')   # (also "#\\9", an id of a tab: written as a booster in places, 2026-12; counted as one, it had made layer 255's level 70 ids, padded onto every rule there)       # the argument of a booster :not(): only ids made of "_" and "\#"


def _skip_string(s, i):
    q = s[i]; i += 1
    while i < len(s):
        if s[i] == '\\': i += 2; continue
        if s[i] == q: return i + 1
        i += 1
    return i


def _match_close(s, i):
    """s[i] is an opening ( [ or {: the index just past its partner."""
    pairs = {'(': ')', '[': ']', '{': '}'}
    stack = [pairs[s[i]]]; i += 1
    while i < len(s) and stack:
        ch = s[i]
        if ch == '\\': i += 2; continue
        if ch in '"\'': i = _skip_string(s, i); continue
        if ch in pairs: stack.append(pairs[ch])
        elif ch == stack[-1]: stack.pop()
        i += 1
    assert not stack, 'unbalanced brackets in the stylesheet'
    return i


def _split_top(s, sep):
    out, cur, i = [], 0, 0
    while i < len(s):
        ch = s[i]
        if ch == '\\': i += 2; continue
        if ch in '"\'': i = _skip_string(s, i); continue
        if ch in '([{': i = _match_close(s, i); continue
        if ch == sep: out.append(s[cur:i]); cur = i + 1
        i += 1
    out.append(s[cur:])
    return out


def parse(css):
    """Minified CSS -> [('rule', selector, declarations) | ('group', head, [nodes]) | ('raw', text)]."""
    nodes, i, n = [], 0, len(css)
    while i < n:
        if css[i] in ' \n\t;': i += 1; continue
        j = i
        while j < n and css[j] not in '{;':
            if css[j] == '\\': j += 2; continue
            if css[j] in '"\'': j = _skip_string(css, j); continue
            if css[j] in '([': j = _match_close(css, j); continue
            j += 1
        head = css[i:j].strip()
        if j >= n or css[j] == ';':                      # a statement (@import, @charset, @layer a,b;)
            if head: nodes.append(('raw', head + ';'))
            i = j + 1; continue
        end = _match_close(css, j)
        body = css[j + 1:end - 1]
        if head.startswith('@'):
            name = re.match(r'@([\w-]+)', head).group(1)
            if name in GROUPS: nodes.append(('group', head, parse(body)))
            else: nodes.append(('raw', head + '{' + body + '}'))
        elif '}' in head:
            # A stray "}" in the source: the browser reads it as part of the next rule's selector, finds the selector
            # invalid and drops that one rule. The same here (so nothing changes); the build says which rule it is.
            print('css_layers: a stray "}" before this rule - the rule is dropped, as browsers drop it: ' + re.sub(r'(?:#_)+', '#_', head)[:90])
        else:
            assert '{' not in body, 'nested rules are not handled: ' + head[:80]
            nodes.append(('rule', head, body))
        i = end
    return nodes


def _ids(sel):
    """How many IDs a selector counts for (the first figure of its specificity)."""
    a, i, n = 0, 0, len(sel)
    while i < n:
        ch = sel[i]
        if ch == '\\': i += 2; continue
        if ch in '"\'': i = _skip_string(sel, i); continue
        if ch == '[': i = _match_close(sel, i); continue
        if ch == '#': a += 1; i += 1; continue
        if ch == '(':
            end = _match_close(sel, i)
            name = re.search(r'::?([\w-]+)\Z', sel[:i])
            name = name.group(1).lower() if name else ''
            arg = sel[i + 1:end - 1]
            if name in ('is', 'not', 'has', 'matches', '-webkit-any', '-moz-any'):
                a += max([_ids(x) for x in _split_top(arg, ',')] or [0])
            elif name in ('nth-child', 'nth-last-child'):
                of = re.search(r'\sof\s', arg)
                if of: a += max([_ids(x) for x in _split_top(arg[of.end():], ',')] or [0])
            elif name in ('slotted', 'host', 'host-context'):
                a += _ids(arg)
            # :where(), :lang(), :nth-of-type() ... count nothing
            i = end; continue
        i += 1
    return a


def _strip_boosters(sel):
    """(selector without its boosters, how many IDs the boosters counted for)."""
    out, boost, i, n = [], 0, 0, len(sel)
    while i < n:
        ch = sel[i]
        if ch == '\\': out.append(sel[i:i + 2]); i += 2; continue
        if ch in '"\'':
            j = _skip_string(sel, i); out.append(sel[i:j]); i = j; continue
        if ch == '[':
            j = _match_close(sel, i); out.append(sel[i:j]); i = j; continue
        if sel.startswith(':not(', i):
            j = _match_close(sel, i + 4)
            arg = sel[i + 5:j - 1]
            if _BOOST_ARG.match(arg):
                boost += len(re.findall(r'(?<!\\)#', arg))
                # a booster standing alone as a compound (" :not(#_)") meant "any element": keep that as "*"
                before = ''.join(out)
                alone_before = (not before) or before[-1] in ' >+~,('
                alone_after = j >= n or sel[j] in ' >+~,)'
                after_is_pseudo_el = sel.startswith('::', j)
                if alone_before and (alone_after or after_is_pseudo_el): out.append('*')
                i = j; continue
            out.append(sel[i:j]); i = j; continue
        if ch == '(':
            j = _match_close(sel, i); out.append(sel[i:j]); i = j; continue
        out.append(ch); i += 1
    return ''.join(out), boost


def _pad(sel, k):
    """Add k IDs to a selector's count (a booster), before its pseudo-element if it has one."""
    if not k: return sel
    i, n, at = 0, len(sel), None
    while i < n:                                         # the last top-level "::" (or legacy :before/:after ...)
        ch = sel[i]
        if ch == '\\': i += 2; continue
        if ch in '"\'': i = _skip_string(sel, i); continue
        if ch in '([': i = _match_close(sel, i); continue
        if sel.startswith('::', i): at = i; i += 2; continue
        m = re.match(r':(before|after|first-line|first-letter)(?![\w-])', sel[i:])
        if m: at = i; i += len(m.group(0)); continue
        if ch in ' >+~': at = None
        i += 1
    b = ':not(' + '#_' * k + ')'
    return sel + b if at is None else sel[:at] + b + sel[at:]


# An id written again and again in one compound ("#music#music#music") is a booster made of a real id: it matches what the
# id alone matches and counts once per copy. Read as the id plus a booster, it no longer raises its layer's level - every
# rule of a layer is padded to the most real ids any of its selectors has (it had made layer 255 pad all its rules to 18).
_REPEAT_ID = re.compile(r'(?<!\\)(#[A-Za-z][\w-]*)(?:\1(?![\w-]))+')


def _split_decls(body):
    normal, important = [], []
    for d in _split_top(body, ';'):
        d = d.strip()
        if not d: continue
        (important if re.search(r'!\s*important\s*\Z', d, re.I) else normal).append(d)
    return ';'.join(normal), ';'.join(important)


def _collect(nodes, path, raws, rules):
    """Flatten to (wrappers, [(selector-without-boosters, total ids, real ids)], normal decls, important decls), in source order."""
    for nd in nodes:
        if nd[0] == 'raw': raws.append(''.join(h + '{' for h in path) + nd[1] + '}' * len(path))   # (@page, @keyframes ... keep their @media)
        elif nd[0] == 'group': _collect(nd[2], path + (nd[1],), raws, rules)
        else:
            normal, important = _split_decls(nd[2])
            sels = []
            for sel in _split_top(nd[1], ','):
                sel = sel.strip()
                if not sel: continue
                sel = _REPEAT_ID.sub(lambda m: m.group(1) + ':not(' + '#_' * (len(m.group(0)) // len(m.group(1)) - 1) + ')', sel)   # ("#music#music": one id and a booster)
                bare, boost = _strip_boosters(sel)
                real = _ids(bare)
                assert _ids(sel) == boost + real, 'id count: ' + sel[:120]
                sels.append((bare, min(boost + real, ID_CAP), real))
            rules.append((path, sels, normal, important))


def _emit(entries):
    """[(wrappers, selector list, declarations)] in source order -> css; neighbours share their wrappers."""
    out, open_path = [], ()
    for path, sel, decls in entries:
        common = 0
        while common < min(len(path), len(open_path)) and path[common] == open_path[common]: common += 1
        out.append('}' * (len(open_path) - common))
        for h in path[common:]: out.append(h + '{')
        open_path = path
        out.append(sel + '{' + decls + '}')
    out.append('}' * len(open_path))
    return ''.join(out)


def _layer_blocks(rules, rmax):
    """The rules as layer blocks. A rule whose selectors count different numbers of IDs is written once per layer, with the
    selectors of that layer (each selector of a list always ranked on its own count)."""
    by = {}
    for path, sels, normal, important in rules:
        per = {}
        for bare, total, real in sels: per.setdefault(total, []).append(_pad(bare, rmax[total] - real))
        for total, lst in per.items():
            if normal: by.setdefault(('n', total), []).append((path, ','.join(lst), normal))
            if important: by.setdefault(('i', total), []).append((path, ','.join(lst), important))
    levels = sorted({t for _, t in by})
    order = [('i', t) for t in reversed(levels)] + [('n', t) for t in levels]
    return ''.join('@layer %s%d{%s}' % (k, t, _emit(by[(k, t)])) for k, t in order if (k, t) in by)


def _levels(rules):
    rmax = {}
    for _, sels, _, _ in rules:
        for _, total, real in sels: rmax[total] = max(rmax.get(total, 0), real)
    return rmax


def layerize(css, extra_levels=()):
    """The whole stylesheet. Writes scripts/css_layers.json (the layers and their paddings) for layerize_inline()."""
    raws, rules = [], []
    _collect(parse(css), (), raws, rules)
    rmax = _levels(rules)
    for t in extra_levels: rmax.setdefault(t, 0)
    levels = sorted(rmax)
    order = ['i%d' % t for t in reversed(levels)] + ['n%d' % t for t in levels]
    json.dump({'rmax': {str(k): v for k, v in sorted(rmax.items())}}, open(MAP_FILE, 'w'))
    return '@layer ' + ','.join(order) + ';' + ''.join(raws) + _layer_blocks(rules, rmax)


def inline_levels(css):
    """The id counts a <style> block's rules use (so the stylesheet can declare those layers)."""
    raws, rules = [], []
    _collect(parse(css), (), raws, rules)
    return sorted(_levels(rules))


def layerize_inline(css):
    """A <style> block of a page that links the stylesheet: the same layers (it must come after the stylesheet)."""
    rmax = {int(k): v for k, v in json.load(open(MAP_FILE))['rmax'].items()}
    raws, rules = [], []
    _collect(parse(css), (), raws, rules)
    for _, sels, _, _ in rules:
        for bare, total, real in sels:
            assert total in rmax, 'no layer for %d ids (%s): rebuild the home page first (build-fast.py)' % (total, bare[:60])
            assert real <= rmax[total], 'layer %d holds no rule with %d real ids (%s)' % (total, real, bare[:60])
    return ''.join(raws) + _layer_blocks(rules, rmax)


if __name__ == '__main__':
    import sys
    src = open(sys.argv[1]).read()
    out = layerize(src)
    print(len(src), '->', len(out))
    if len(sys.argv) > 2: open(sys.argv[2], 'w').write(out)
