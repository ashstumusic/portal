#!/usr/bin/env python3
"""Bake the current releases/videos/journal content directly into the
static index.html, mirroring index-src.html's renderReleaseCard /
renderVideoCard / renderJournalEntry / renderFeatured JS functions.

Why: index.html normally ships with empty #releases-grid / #video-grid
/ #journal-list containers that JS fills in at runtime by fetching
releases.json / videos.json / journal.json. That's invisible to any
crawler or scraper that doesn't execute JavaScript (most AI/LLM
crawlers included) - they'd see three empty <div>s. This script
injects the same HTML those JS functions would produce directly into
index.html after build-fast.py runs, so the raw HTML payload already
has the real content. JS still re-fetches and re-renders on top for
real browsers, so this is purely additive - it only changes what a
non-JS request sees.

Must run AFTER build-fast.py, against its freshly-built index.html
(whose grid containers are still pristine/empty) - not designed to be
idempotent against an already-injected file.
"""
import html as htmlmod
import json
import os
import re
import sys

from build_lyrics_pages import stanzas, slugify

LYRICS = {}   # lyrics.json, loaded in main()


def song_words(releases, lyrics):
    """One-word lookups for the site's search: {'songs': [...], 'words': {word: index}}.
    See scripts/song_keys.py."""
    import song_keys
    songs, used = [], set()
    for rel in releases:
        rows = [(t['title'], bool((lyrics.get(t['file']) or {}).get('lines')), False) for t in rel.get('tracks', [])]
        rows += [(u['title'], bool((lyrics.get(u.get('lyrics') or '') or {}).get('lines')), True) for u in rel.get('upcoming', [])]
        for title, has_page, unreleased in rows:
            slug = slugify(title)
            if has_page:
                if slug in used:
                    slug = f"{slug}-{slugify(rel['name'])}"
                used.add(slug)
            songs.append({'title': title, 'release': rel['name'], 'slug': slug if has_page else '', 'unreleased': unreleased})
    keys, lookup = song_keys.assign([s['title'] for s in songs])
    index = {s['title']: i for i, s in enumerate(songs)}
    for s in songs:
        s['key'] = keys[s['title']]
    return {'songs': songs, 'words': {w: index[t] for w, t in sorted(lookup.items())}}


def lyrics_html(file):
    """A song's full lyrics as a collapsed panel (one <p> per verse), so
    crawlers and no-JS readers get them in the page itself."""
    entry = LYRICS.get(file)
    if not entry or not entry.get('lines'):
        return ''
    verses = ''.join('<p>' + '<br>'.join(esc(l) for l in v) + '</p>' for v in stanzas(entry, file))
    return f'<details class="rel-lyrics-static"><summary>Lyrics</summary>{verses}</details>'

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)


def esc(s):
    if s is None:
        return ''
    return (str(s).replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
            .replace('"', '&quot;').replace("'", '&#39;'))


def enc_path(p):
    return p.replace('"', '%22')


def full_date(iso):
    """'2026-06-12' -> 'June 12, 2026'"""
    y, m, d = iso.split('-')
    return f"{['January','February','March','April','May','June','July','August','September','October','November','December'][int(m) - 1]} {int(d)}, {y}"



def run_time(secs):
    """A release's total length in words, as on its card: "34 min", "1 hr 5 min"."""
    m = int(round(secs / 60))
    return f'{m // 60} hr {m % 60} min' if m >= 60 else f'{max(m, 1)} min'

def rel_kind(rel):
    """"LP Album" / "EP Album" in place of a bare "Album" (owner, 2026-12-04); same as relKind in index-src.html."""
    t = str(rel.get("type", "")); l = t.lower()
    return 'LP Album' if l in ('album', 'lp') else 'EP Album' if l == 'ep' else t


def rel_meta_line(rel):
    """The line under the latest release's name in the hero (owner, 2026-12-04); same as relMetaLine in index-src.html."""
    a = [rel_kind(rel)]
    d = full_date(rel["date"]) if rel.get("date") else str(rel["year"]) if rel.get("year") else ''
    sm = re.sub(r'<[^>]+>', '', rel_summary(rel, rel.get("upcoming") or []))
    if d: a.append(d)
    if sm: a.append(sm)
    return ' · '.join(a)


def rel_summary(rel, upcoming):
    """The line under an album's name (owner, 2026-11-24: "keep polishing the release cards"): how many songs and how
    long, so every album card says the same things in the same place; an album still coming out also says how many are
    ready ("4 of 10 songs out · 14 min · the rest coming soon", which says why some rows are dim). The matching
    JavaScript is relSummary in index-src.html."""
    tr = rel.get("tracks") or []
    if not tr or (len(tr) == 1 and not upcoming): return ''
    secs = sum(t.get("secs", 0) for t in tr)
    t = f'<span class="rp-len"><span class="rp-sep"> · </span>{run_time(secs)}</span>' if secs else ''
    if rel.get("runtime"):   # (the whole album's length, as the owner gives it in links.txt: "about 30 min")
        t = f'<span class="rp-len"><span class="rp-sep"> · </span>≈ {run_time(rel["runtime"] * 60)}</span>'
    if upcoming:
        return f'<p class="rel-progress">{len(tr) + len(upcoming)} tracks{t}</p>'   # (owner, 2026-12-05: "just say 10 songs", and "tracks" for "songs")   # (owner, 2026-12-04: 'remove "the rest coming soon" from my Anima')
    return f'<p class="rel-progress">{len(tr)} tracks{t}</p>'

def render_release_card(rel, r_idx):
    kind_word = ('Single cover: ' if rel['type'] == 'Single'
                 else 'EP cover: ' if rel['type'] == 'EP'
                 else 'Album cover: ')
    btns = ''
    listen = ''   # streaming links: the card's availability line, apart from its own actions
    if rel.get('apple'):
        listen += (f'<a href="{esc(rel["apple"])}" target="_blank" rel="noopener noreferrer" class="rel-btn" '
                  f'aria-label="Listen on Apple Music: {esc(rel["name"])}" itemprop="url">'
                   f'<span class="pt pt--apple" aria-hidden="true"></span> Apple Music</a>')
    if rel.get('spotify'):
        listen += (f'<a href="{esc(rel["spotify"])}" target="_blank" rel="noopener noreferrer" class="rel-btn" '
                  f'aria-label="Listen on Spotify: {esc(rel["name"])}">'
                   f'<span class="pt pt--spotify" aria-hidden="true"></span> Spotify</a>')
    for key, store in (('ytmusic', 'YouTube Music'), ('deezer', 'Deezer')):
        if rel.get(key):
            listen += (f'<a href="{esc(rel[key])}" target="_blank" rel="noopener noreferrer" class="rel-btn" '
                       f'aria-label="Listen on {store}: {esc(rel["name"])}"><span class="pt pt--{key}" aria-hidden="true"></span> {store}</a>')
    import datetime as _dt
    _out = bool(rel.get('date')) and rel['date'] <= _dt.date.today().isoformat()   # (already out, not on the services yet)
    # (owner, 2026-11-23: "the coming soon tag should be near the top by the release year": a tag in the date line)
    _clock = ('<svg class="soon-ico" aria-hidden="true" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
              'stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/></svg>')
    rel_tag = (f'<span class="rel-tag">{_clock}<span>Coming soon to streaming</span></span>'
               if not listen or rel.get('soon') else '')
    status = ''
    if listen:
        status += (f'<div class="rel-listen"><span class="rel-listen-label" id="rel-listen-{r_idx}">Listen on</span>'
                   f'<span class="rel-stores" role="group" aria-labelledby="rel-listen-{r_idx}">{listen}</span></div>')
    else:   # (not on streaming yet: the same card, its buttons grey and inert - owner, 2026-12-06)
        _off = ''.join(f'<span class="rel-btn rel-off" aria-disabled="true"><span class="pt pt--{k}" aria-hidden="true"></span> {n}</span>'
                       for k, n in (('apple', 'Apple Music'), ('spotify', 'Spotify'), ('ytmusic', 'YouTube Music'), ('deezer', 'Deezer')))
        status += (f'<div class="rel-listen rel-listen--off"><span class="rel-listen-label" aria-hidden="true">Listen on</span>'
                   f'<span class="rel-stores" role="group" aria-label="{esc(rel["name"])} is not on streaming services yet">{_off}</span></div>')
    tracklist = ''
    upcoming = rel.get('upcoming', [])
    if len(rel['tracks']) + len(upcoming) > 1:
        rows = [(t.get('num', i + 1), esc(t['title']) + lyrics_html(t['file'])) for i, t in enumerate(rel['tracks'])]
        rows += [(u['num'], 'Unreleased (not released yet)') for u in upcoming]   # (no name, no lyrics: owner, 2026-12-05)
        items = ''.join(f'<li value="{n}">{title}</li>' for n, title in sorted(rows, key=lambda r: r[0]))
        tracklist = (f'<div class="rel-tracklist" id="tracklist-{r_idx}">'
                     f'<ol aria-label="Tracklist for {esc(rel["name"])}">{items}</ol></div>')
    # (aria-label: the visible words, "10 tracks", plus which album - three buttons that differ only by a number tell a
    # screen-reader user nothing about what each one opens)
    tl_toggle = (f'<button type="button" class="rel-tl-toggle" aria-expanded="false" aria-controls="tracklist-{r_idx}">'
                 '<svg class="rel-tl-ico" aria-hidden="true" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><polyline points="6 9 12 15 18 9"/></svg>'
                 '<span class="rel-tl-label"><span class="tlx-show">Expand</span><span class="tlx-hide">Close</span></span>'
                 '<span class="rel-tl-more"><svg class="rel-tl-chev" aria-hidden="true" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
                 f'stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><polyline points="6 9 12 15 18 9"/></svg><span class="rel-tl-word rel-tl-word--show">Expand</span><span class="rel-tl-word rel-tl-word--hide">Close</span><span class="sr-only"> the tracklist for {esc(rel["name"])}</span></span></button>') if tracklist else ''
    return (f'<article class="rel-card" aria-label="{esc(rel["name"])} - {esc(rel["type"])} by ash stu" '
            f'itemscope itemtype="https://schema.org/MusicAlbum">'
            f'<div class="rel-info"><p class="rel-cat"><span class="rel-cat-main">{esc(rel_kind(rel))}'
            + (f'<span class="rel-year"><span class="rel-sep"> · </span><time itemprop="datePublished" datetime="{rel["date"]}">{full_date(rel["date"])}</time></span>' if rel.get("date")
               else f'<span class="rel-year"><span class="rel-sep"> · </span><time itemprop="datePublished">{rel["year"]}</time></span>' if rel.get("year") else '') +
            f'</span>{rel_tag}</p><h3 class="rel-name" itemprop="name">{esc(rel["name"])}</h3>'
            + rel_summary(rel, upcoming)   # (owner, 2026-11-24: "the music cards still do not look as good as they can" - says why some rows are dim)
            + '</div>'
            + (f'<div class="rel-avail">{status}</div>' if status else '') +
            f'<div class="rel-art-wrap">'
            f'<img src="{esc(rel["art"])}" alt="{esc(kind_word + rel["name"])}" '
            + (f'srcset="{esc(rel["art"].replace(" ", "%20"))} 504w, {esc(rel["art2x"].replace(" ", "%20"))} 800w" sizes="(max-width: 767px) 160px, 304px" ' if rel.get("art2x") else '') +
            f'class="rel-art" width="504" height="504" loading="lazy" decoding="async" itemprop="image"/>'
            f'</div>'
            f'<div class="rel-btns">{btns}</div>'
            f'{tl_toggle}'
            f'{tracklist}'
            f'{lyrics_html(rel["tracks"][0]["file"]) if len(rel["tracks"]) == 1 and not upcoming else ""}</article>')


RELEASES_FOR_VIDEOS = []   # (set in main: the album each video's song was released on, for its card)
def video_album(title, upcoming=False):   # the album the song is on (released) or will be on (upcoming)
    for r in RELEASES_FOR_VIDEOS:
        for t in (r.get('upcoming' if upcoming else 'tracks') or []):
            if t['title'].lower() == title.lower(): return r['name']
    return ''
def video_from(title):
    out, soon = video_album(title), video_album(title, True)
    if out: return f'<span class="vid-from-word">From </span><a href="/albums/{slugify(out)}/">{esc(out)}</a>'
    if soon: return f'<span class="vid-from-word">From </span><a href="/albums/{slugify(soon)}/">{esc(soon)}</a>'
    return ''
def render_video_card(v, v_idx):
    yt_btn = ''
    if v.get('youtube'):
        yt_btn = (f'<a class="vid-yt vid-ytbig" href="{esc(v["youtube"])}" target="_blank" rel="noopener noreferrer" '
                  f'aria-label="Watch &quot;{esc(v["title"])}&quot; on YouTube">'
                  f'<span class="pt pt--youtube" aria-hidden="true"></span><span class="btn-word">YouTube</span></a>')
    if v.get('thumb'):
        srcset = (f' srcset="{esc(v["thumb"].replace(" ", "%20"))} 576w, {esc(v["thumb2x"].replace(" ", "%20"))} 1280w" sizes="(max-width: 767px) 160px, 400px"' if v.get('thumb2x') else '')
        thumb_el = f'<img src="{esc(v["thumb"])}"{srcset} alt="Video: {esc(v["title"])} by ash stu" width="576" height="324" loading="lazy" decoding="async"/>'
    else:
        thumb_el = f'<video src="{enc_path(v["file"])}" preload="metadata" muted playsinline aria-label="Video thumbnail" alt="Video thumbnail"></video>'
    # Laid out like an album card: the title (and the album it is from), then one row of two buttons - Play, and YouTube,
    # the larger; the thumbnail on the right with nothing over it. Only Play plays (not the card or the thumbnail).
    return (f'<div class="vid-card-wrap">'
            f'<div class="vid-info"><h3 class="vid-title">{esc(v["title"])}</h3>'   # (no "Video · year" line: the section says Videos and every year was the same)
            + (f'<p class="vid-from">{video_from(v["title"])}</p>' if video_from(v['title']) else '<p class="vid-from vid-from--unreleased">Unreleased</p>')
            + (f'<p class="vid-len"><span class="sr-only">Length </span>{max(round(int(v["secs"]) / 60), 1)} min</p>' if v.get('secs') else '')   # (on no release: said so - owner, 2026-11-28, on "Brain Dead Corollary")
            + '</div>'
            f'<button type="button" class="vid-card" tabindex="-1" aria-hidden="true" data-video-index="{v_idx}">'
            f'<span class="vid-thumb">{thumb_el}</span>'
            f'</button>'
            f'<div class="vid-btns">{yt_btn}<button type="button" class="vid-yt vid-play" data-video-index="{v_idx}" aria-label="Play &quot;{esc(v["title"])}&quot;">'
            f'<svg width="14" height="14" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><polygon points="5,3 19,12 5,21"/></svg><span class="btn-word">Play</span></button></div>'
            f'</div>')


def inject_container(page, container_id, cls_attr, inner_html):
    pattern = re.compile(
        r'(<div [^>]*id="' + re.escape(container_id) + r'"[^>]*>)\s*(</div>)'
    )
    new_page, n = pattern.subn(lambda m: m.group(1) + inner_html + m.group(2), page, count=1)
    if n != 1:
        print(f'  WARNING: could not find empty #{container_id} container to inject into', file=sys.stderr)
    return new_page


def render_kit_shell(page):
    """The press kit card as the page script first draws it (collapsed), written into the page so it is there from the
    first paint: the script later draws the same card in its place, so nothing moves (it used to arrive after the
    first paint and push every section below it down - a visible jump on pages opened at /music/, /videos/, /about/).
    Built from the page's own kit data, exactly as renderPressKit() in index-src.html builds it; marked .kit-shell and
    hidden without JavaScript (those visitors get the section's plain links instead)."""
    import urllib.parse
    m = re.search(r'<script type="application/json" id="kit-data">(.*?)</script>', page, re.S)
    if not m:
        return ''
    kit = json.loads(m.group(1))
    files = kit.get('files') or []
    if not files:
        return ''
    facts = kit.get('facts') or {}
    photos = [f for f in files if f.get('type') == 'photo']
    n_songs = len([f for f in files if f.get('type') == 'song'])
    has_lyr = any(f.get('type') == 'text' and re.search('lyrics', f.get('name', ''), re.I) for f in files)
    n_vids = len([f for f in files if f.get('type') == 'video'])
    sheet = next((f for f in files if f.get('type') == 'text' and re.search('fact sheet', f.get('name', ''), re.I)), None)
    lead = next((f for f in photos if re.search(r'headshot(?!-\d)', f.get('name', ''), re.I)), None) or next((f for f in photos if not re.search('logo', f.get('name', ''), re.I)), None)
    in_kit = [f"{n_songs} {'audio track' if n_songs == 1 else 'audio tracks'}"]   # (no "with lyrics": owner, 2026-12-04)
    if n_vids: in_kit.append(f"{n_vids} {'live video' if n_vids == 1 else 'live videos'}")
    if photos: in_kit.append(f"{len(photos)} {'photo' if len(photos) == 1 else 'photos'}")
    # (owner, 2026-12-03: "put facts and lyrics in the press kit description first" - the two documents lead the line, as
    #  one item: "Facts and lyrics, 3 audio tracks with lyrics, 2 live videos and 5 photos.")
    docs = (['facts'] if sheet else []) + (['lyrics'] if has_lyr else [])   # (plain words: each has its own row in the open kit)
    if docs: in_kit.insert(0, ' and '.join(docs))
    # (the bio is no longer named on the line: owner, 2026-11-30 - it is still in the open kit)
    in_kit_html = (', '.join(in_kit[:-1]) + ' and ' + in_kit[-1]) if len(in_kit) > 1 else in_kit[0]
    facts_html = ''   # (no line of description under any section's heading: owner, 2026-12-04)
    # the card's heading, as an album card's: the update date in the gold line, the name as the title
    upd = f'<span class="rel-year"> <time datetime="{esc(kit["updated"])}">{full_date(kit["updated"])}</time></span>' if kit.get('updated') else ''
    info = ''   # (no "Updated" date: owner, 2026-11-25, "remove the date updated on the epk"; no "ash stu" title: owner, 2026-11-23)
    art = ''; kit_types = ''
    kinds = ''
    if lead and lead.get('thumb'):
        # (the kinds of thing in the kit, as tags on the photo - Songs, Videos, Photos, Text: owner's request)
        _icons = {'song': '<svg class="kit-type-ico" aria-hidden="true" focusable="false" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M9 18V5.5l11-2V16"/><circle cx="6.5" cy="18" r="2.5"/><circle cx="17.5" cy="16" r="2.5"/></svg>', 'video': '<svg class="kit-type-ico" aria-hidden="true" focusable="false" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="6" width="13" height="12" rx="2.5"/><path d="m16 10.5 5-3v9l-5-3"/></svg>', 'photo': '<svg class="kit-type-ico" aria-hidden="true" focusable="false" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="4.5" width="18" height="15" rx="2.5"/><circle cx="9" cy="10" r="1.8"/><path d="m21 16-5-5-8.5 8.5"/></svg>', 'text': '<svg class="kit-type-ico" aria-hidden="true" focusable="false" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/><path d="M14 3v5h5"/><path d="M9 13h6M9 17h6"/></svg>'}
        _names = {'song': 'Audio Tracks', 'video': 'Live Videos', 'photo': 'Photographs', 'text': 'Documents'}   # (as the open kit's section is called: owner, 2026-11-25)
        _seen = [k for k in ['song', 'video', 'photo', 'text'] if any(('text' if f.get('type') == 'lyrics' else f.get('type')) == k for f in files)]
        kit_types = ('<p class="kit-types"><span class="sr-only">In the kit: </span>' + ''.join(f'<span class="kit-type kit-type--{k}">{_icons[k]}<span class="kit-type-word">{_names[k]}</span></span>' for k in _seen) + '</p>') if _seen else ''
        # (no photo: the kinds as four tiles under the summary - owner, 2026-11-28)
        art = ''
        kinds = ('<div class="epk-kinds"><span class="epk-kinds-label" id="epk-kinds-l">In the press kit</span><div class="epk-kinds-grid" role="group" aria-labelledby="epk-kinds-l">'
                 + ''.join(f'<button type="button" class="epk-kind" data-kind="{k}">{_icons[k]}<span class="kit-type-word">{_names[k]}</span></button>' for k in _seen) + '</div></div>') if _seen else ''
    btns = ('<div class="rel-btns"><button type="button" class="rel-btn rel-dl epk-show" aria-expanded="false" aria-label="Expand the bio, audio tracks, live videos, photographs, fact sheet and lyrics sheet">'
            '<svg class="rel-dl-ico epk-show-chev" aria-hidden="true" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><polyline points="6 9 12 15 18 9"/></svg><span class="btn-word" aria-hidden="true">Expand</span></button>'
            '<a href="Images/press-kit/Ash%20Stu%20-%20Fact%20Sheet.txt" class="rel-btn rel-dl epk-zip" aria-label="Download the Press Kit" title="Download the Press Kit">'
            '<svg class="rel-dl-ico" aria-hidden="true" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 4v11"/><path d="M7 11l5 5 5-5"/><path d="M5 20h14"/></svg><span class="btn-word" aria-hidden="true">Download</span></a>'
            '<p class="epk-progress" role="status" aria-live="polite"></p></div>')
    return ('<article class="rel-card epk-card kit-collapsed kit-shell" data-release="-1" aria-label="ash stu press kit">'
            + info +
            '<div class="rel-avail epk-about">' + f'<div class="epk-facts">{facts_html}</div>{kinds}</div>'
            + art + btns + '</article>')


def inject_featured(page, rel, rel_idx=0):
    if not rel:
        return page
    # (the cover is filled in once the home photo is in - data-src/data-srcset, the script after it in index-src.html - and a plain copy
    # sits in <noscript> for a page without scripts: 2026-12-18)
    _srcset = (f'{esc(rel["art"].replace(" ", "%20"))} 504w, {esc(rel["art2x"].replace(" ", "%20"))} 800w' + (f', {esc(rel["art3x"].replace(" ", "%20"))} {int(rel["art3w"])}w' if rel.get('art3x') else '')) if rel.get('art2x') else ''
    _sizes = '(max-width: 767px) 240px, 490px'
    page = re.sub(
        r'<img data-src="[^"]*" alt="[^"]*"(\s*class="featured-art featured-art-rounded")',
        lambda m: '<img data-src="' + esc(rel['art']) + '"' + (f' data-srcset="{_srcset}" data-sizes="{_sizes}"' if _srcset else '') + f' alt="{esc(rel["name"])}"' + m.group(1),
        page, count=1,
    )
    page = re.sub(
        r'<noscript><img src="[^"]*" alt="[^"]*"(\s*class="featured-art featured-art-rounded")',
        lambda m: '<noscript><img src="' + esc(rel['art']) + '"' + (f' srcset="{_srcset}" sizes="{_sizes}"' if _srcset else '') + f' alt="{esc(rel["name"])}"' + m.group(1),
        page, count=1,
    )
    page = re.sub(
        r'(id="featured-play"[^>]*aria-label=")[^"]*(")',
        lambda m: m.group(1) + 'Play ' + esc(rel['name']) + m.group(2),
        page, count=1,
    )
    page = re.sub(
        r'(id="featured-play"[^>]*title=")[^"]*(")',
        lambda m: m.group(1) + 'Play ' + esc(rel['name']) + m.group(2),
        page, count=1,
    )
    page = re.sub(
        r'(<span class="featured-kicker">)[^<]*(</span>)',
        lambda m: m.group(1) + esc(rel_kind(rel)) + m.group(2),
        page, count=1,
    )
    page = re.sub(
        r'(<p class="featured-meta"[^>]*>)[^<]*(</p>)',
        lambda m: m.group(1) + esc(rel_meta_line(rel)) + m.group(2),
        page, count=1,
    )
    _tl = rel['name'] + ': open it in Music, with its ' + (('streaming links' + (' and download' if rel.get('zip', {}).get('files') and rel.get('tracks') else '')) if (rel.get('apple') or rel.get('spotify')) else 'download' if rel.get('zip', {}).get('files') else 'tracklist')
    _hz2 = bool(rel.get('zip', {}).get('files') and rel.get('tracks')); _hs2 = bool(rel.get('apple') or rel.get('spotify'))
    page = re.sub(r'(<span id="f-title-desc" hidden>)[^<]*(</span>)', lambda m: m.group(1) + 'Shows its tracklist' + ((', streaming links and download' if _hz2 else ' and streaming links') if _hs2 else (' and download' if _hz2 else '')) + ', in Music' + m.group(2), page, count=1)
    page = re.sub(r'(id="featured-open" aria-label=")[^"]*(" aria-describedby="f-title-desc" title=")[^"]*(")', lambda m: m.group(1) + 'Expand ' + esc(rel['name']) + m.group(2) + 'Expand ' + esc(rel['name']) + m.group(3), page, count=1)   # (the round Open on the cover: owner, 2026-12-09)   # (the title is the way in: owner, 2026-12-09)
    page = re.sub(
        r'(<p class="featured-title"[^>]*>)[^<]*(</p>)',
        lambda m: m.group(1) + esc(rel['name']) + m.group(2),
        page, count=1,
    )
    # The button beside Play: to the album in Music (owner, 2026-12-09: no streaming buttons or Download in the panel)
    _hz = bool(rel.get('zip', {}).get('files') and rel.get('tracks')); _hs = any(rel.get(k) for k in ('apple', 'spotify', 'ytmusic', 'deezer'))
    _w = 'Stream or download' if _hs and _hz else 'Download' if _hz else 'Stream' if _hs else 'Tracklist'
    _gl = f"{_w} {rel['name']}: go to it in Music, with its " + ('streaming links and download' if _hs and _hz else 'download' if _hz else 'streaming links' if _hs else 'tracklist')
    page = page.replace('<span class="btn-word f-go-word" aria-hidden="true">Stream or download</span>', f'<span class="btn-word f-go-word" aria-hidden="true">{_w}</span>', 1)
    page = re.sub(r'(<button type="button" class="rel-btn f-go" id="featured-go" aria-label=")[^"]*(" title=")[^"]*(")',
                  lambda m: m.group(1) + esc(_gl) + m.group(2) + esc(_gl) + m.group(3), page, count=1)
    # Badge doubles as the release-status tag: no streaming links yet
    # reads "Coming soon to streaming" instead of "Latest Release". The .soon
    # class flips it gold (see .featured-badge.soon in styles.css) - the
    # class is rewritten along with the text so the static snapshot always
    # matches what the JS render would produce.
    has_links = bool(rel.get('apple') or rel.get('spotify'))
    badge = ('<span class="party-dot" aria-hidden="true"></span> Latest Release'   # (the same red siren dot the script draws: a star flashed here before it - owner, 2026-11-28)
             if has_links else '<svg class="soon-ico" aria-hidden="true" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/></svg> Upcoming Release')   # (owner, 2026-12-13: My Anima, "the upcoming release")   # (with the clock the script draws - SOON_ICON in index-src.html - so the panel is fitted, before the script runs, as it will stand: 2026-12-18)
    badge_cls = 'featured-badge' if has_links else 'featured-badge soon'
    page = re.sub(
        r'<span class="featured-badge[^"]*"([^>]*)>.*?(</span>\s*<div class="featured-art-wrap)',
        lambda m: f'<span class="{badge_cls}"' + m.group(1) + '>' + badge + m.group(2),
        page, count=1, flags=re.DOTALL,
    )
    page = page.replace('<div class="hero-split-right" id="party" role="region" aria-label="Latest release"', '<div class="hero-split-right' + ('' if has_links else ' is-soon') + '" id="party" role="region" aria-label="' + ('Latest release' if has_links else 'Upcoming release') + '"', 1)   # (is-soon as the script sets it: 2026-12-18)
    return page


def main():
    with open('releases.json', encoding='utf-8') as f:
        releases = json.load(f)
    with open('videos.json', encoding='utf-8') as f:
        videos = json.load(f)
    with open('lyrics.json', encoding='utf-8') as f:
        LYRICS.update(json.load(f))

    # Cover art and video thumbnails stay ordinary image files (lazy-loaded,
    # cached, shared by the homepage and every song page). They used to be
    # baked in as base64, twice (cards + data-all): 620KB of an 800KB page,
    # and because the embedded copy then never matched the live .json files,
    # the script re-rendered everything and downloaded the images anyway.

    with open('index.html', encoding='utf-8') as f:
        page = f.read()

    RELEASES_FOR_VIDEOS[:] = releases
    releases_html = ''.join(render_release_card(r, i) for i, r in enumerate(releases))
    videos_html = ''.join(render_video_card(v, i) for i, v in enumerate(videos))

    page = inject_container(page, 'releases-grid', 'releases-grid', releases_html)
    page = inject_container(page, 'epk-card', 'epk-card-slot', render_kit_shell(page))   # (the press kit card from the first paint: see render_kit_shell)
    # Every song with lyrics as structured data (MusicComposition + lyrics text).
    comps, used_slugs = [], set()
    for rel in releases:
        for i, t in enumerate(rel['tracks']):
            entry = LYRICS.get(t['file'])
            if not entry or not entry.get('lines'):
                continue
            text = '\n\n'.join('\n'.join(v) for v in stanzas(entry, t['file']))
            # Each song's own lyrics page (same slugs as build_lyrics_pages.py);
            # structured data only - nothing on the homepage links to it.
            slug = slugify(t['title'])
            if slug in used_slugs:
                slug = f"{slug}-{slugify(rel['name'])}"
            used_slugs.add(slug)
            song_url = f'https://ashstu.art/lyrics/{slug}/'
            comps.append({'@type': 'MusicComposition', 'name': t['title'], 'inLanguage': 'en',
                          'url': song_url, 'mainEntityOfPage': song_url,
                          'composer': {'@id': 'https://ashstu.art/#artist'}, 'lyricist': {'@id': 'https://ashstu.art/#artist'},
                          'lyrics': {'@type': 'CreativeWork', 'inLanguage': 'en', 'text': text},
                          'recordedAs': {'@type': 'MusicRecording', 'name': t['title'], 'byArtist': {'@id': 'https://ashstu.art/#artist'},
                                         'inAlbum': {'@type': 'MusicAlbum', 'name': rel['name']}, 'position': t.get('num', i + 1)}})
    # unreleased songs with lyrics (traditional songs credited as such)
    for rel in releases:
        for u in rel.get('upcoming', []):
            entry = LYRICS.get(u.get('lyrics') or '')
            if not entry or not entry.get('lines'):
                continue
            slug = slugify(u['title'])
            if slug in used_slugs:
                slug = f"{slug}-{slugify(rel['name'])}"
            used_slugs.add(slug)
            song_url = f'https://ashstu.art/lyrics/{slug}/'
            text = '\n\n'.join('\n'.join(v) for v in stanzas(entry, None))
            who = {'@type': 'Person', 'name': 'Traditional'} if u.get('traditional') else {'@id': 'https://ashstu.art/#artist'}
            comps.append({'@type': 'MusicComposition', 'name': u['title'], 'inLanguage': 'en', 'url': song_url, 'mainEntityOfPage': song_url,
                          'composer': who, 'lyricist': who,
                          'lyrics': {'@type': 'CreativeWork', 'inLanguage': 'en', 'text': text}})
    if comps:
        ld = json.dumps({'@context': 'https://schema.org', '@graph': comps}, ensure_ascii=False).replace('</', '<\\/')
        # (at the end of the page, not in the head: 48KB there held back the stylesheet and the first paint)
        # (2026-12-18, "sub 1 second": not in the page at all - its 48 KB came down the line beside the home photo. Its own file, put
        # into the page when the page has loaded and is idle; search engines that run the page still read it. Song pages drop it.)
        import hashlib, glob as _g
        _ldf = f"lyrics-ld.{hashlib.sha256(ld.encode()).hexdigest()[:8]}.json"
        for _o in _g.glob('lyrics-ld.*.json'):
            if _o != _ldf: os.remove(_o)
        open(_ldf, 'w', encoding='utf-8').write(ld)
        page = page.replace('</body>', '<script id="lyrics-ld-src">addEventListener("load",function(){(window.requestIdleCallback||setTimeout)(function(){fetch("/' + _ldf + '").then(function(r){return r.ok?r.text():null}).then(function(t){if(!t)return;var x=document.createElement("script");x.type="application/ld+json";x.id="lyrics-ld";x.textContent=t;document.body.appendChild(x)}).catch(function(){})},{timeout:5000})})</script>\n</body>', 1)
    page = inject_container(page, 'video-grid', 'video-grid', videos_html)
    featured = next((r for r in releases if r.get('featured')), releases[0] if releases else None)
    page = inject_featured(page, featured, releases.index(featured) if featured else 0)

    # Embed the content JSON directly in the page so the runtime JS can
    # render instantly with zero fetches on first paint. The JS still
    # revalidates against the live .json files in the background (content
    # added purely via the GitHub web UI, with no local rebuild, would
    # otherwise go stale here).
    with open('lyrics.json', encoding='utf-8') as f:
        lyrics = json.load(f)
    combined = {
        'releases': releases, 'videos': videos,
        'lyrics': lyrics,
        'keys': song_words(releases, lyrics),
    }
    payload = json.dumps(combined, separators=(',', ':')).replace('</', '<\\/')
    # (2026-12-18, "sub 1 second": the content is its own file, fetched when the home photo is in - with the full stylesheet - and put
    # back into the page as the same data-all block before the main script runs (the loader, build-fast.py). In the page it was 62 KB
    # coming down the line beside the photo. One file for every page, so the browser keeps it.)
    import hashlib, glob as _g
    _df = f"data.{hashlib.sha256(payload.encode()).hexdigest()[:8]}.json"
    for _o in _g.glob('data.*.json'):
        if _o != _df and _o != 'data.json': os.remove(_o)
    open(_df, 'w', encoding='utf-8').write(payload)
    blocks = f'<script>window.__dataUrl="/{_df}"</script>'
    # The data must sit BEFORE the script that reads it (readEmbedded('data-all') runs as that script executes).
    # It used to go before the last <script> on the page, which stopped being the main one once later scripts were
    # added: the page then never found its own data, always waited on the three .json requests, and lost its
    # releases if one of them failed.
    # (The main script is now its own deferred file, main.<hash>.js: the data goes just before its tag.)
    if "readEmbedded('data-all')" in page:
        idx = page.rindex('<script', 0, page.index("readEmbedded('data-all')"))
    else:
        # (the scripts are started by a small loader after the first paint: the data goes just before it)
        _ld = '<script>(function(s){var d=document,done=0'
        idx = page.index(_ld) if _ld in page else page.index('<script src="main.')
    page = page[:idx] + blocks + page[idx:]

    # Each section's line on what it holds (owner, 2026-11-28: "add a small description to each section"), counted from
    # the same data as the cards, so it never falls out of step with them.
    n_rel = len(releases); kinds = {}
    for r in releases: kinds[(r.get('type') or 'Release').lower()] = kinds.get((r.get('type') or 'Release').lower(), 0) + 1
    word = lambda k, n: f"{n} {k}{'' if n == 1 else 's'}"
    rel_words = ' and '.join(word(k, n) for k, n in kinds.items())
    n_out = sum(len(r.get('tracks') or []) for r in releases); n_soon = sum(len(r.get('upcoming') or []) for r in releases)
    music_desc = f"{rel_words[0].upper() + rel_words[1:]}."   # (no song counts: owner, 2026-11-28)   # (no "Play any of them here.": owner, 2026-11-28)
    video_desc = f"{word('video', len(videos))}."   # (no "to watch here or on YouTube.": owner, 2026-11-28)
    for key, text in (('music', music_desc), ('videos', video_desc)):
        page = re.sub(r'(<p class="sec-desc" data-desc="' + key + r'">)[^<]*(</p>)', lambda m: m.group(1) + esc(text) + m.group(2), page, count=1)
    with open('index.html', 'w', encoding='utf-8') as f:
        f.write(page)
    print(f'Prerendered {len(releases)} release(s), {len(videos)} video(s) '
          f'into index.html')


if __name__ == '__main__':
    main()
    # Song pages are copies of this page (one per song, with that song
    # opened): rebuild them whenever index.html changes, so they never point
    # at bundles that no longer exist.
    import subprocess, sys
    subprocess.run([sys.executable, os.path.join('scripts', 'build_lyrics_pages.py')], check=True)
    # The home page's first-screen CSS inline and the full stylesheet loaded without blocking (scripts/critical_css.py) -
    # last, so the pages copied from index.html above keep the plain stylesheet link.
    subprocess.run([sys.executable, os.path.join('scripts', 'critical_css.py')], check=True)
