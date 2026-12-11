#!/usr/bin/env python3
"""Scan Audio/ and Video Files/ and emit releases.json and videos.json at the
repo root. Run by the update-content GitHub Action whenever those folders
change - see .github/workflows/update-content.yml.

Can also be run locally: python3 scripts/generate_content.py
"""
import datetime
import json
import os
import re
import subprocess
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import album_zip

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)

AUDIO_EXTS = ('.mp3',)
VIDEO_EXTS = ('.mp4', '.mov', '.webm')
ART_EXTS = ('.webp', '.png', '.jpg', '.jpeg')


def video_secs(path):
    """{'secs': whole seconds} for a video file, or {} if it cannot be read."""
    try:
        from mutagen.mp4 import MP4
        return {'secs': int(round(MP4(path).info.length))}
    except Exception:
        return {}

def git_first_added_epoch(path):
    """Epoch timestamp of the first commit that added anything under path.
    Falls back to 0 (sorts last) if the path isn't tracked yet - e.g. it
    was only just added in the same run this script is scanning."""
    try:
        out = subprocess.run(
            ['git', 'log', '--diff-filter=A', '--follow', '--format=%at', '--', path],
            capture_output=True, text=True, check=False
        ).stdout.strip()
        if out:
            return int(out.splitlines()[-1])
    except Exception:
        pass
    return 0


def strip_track_prefix(filename_no_ext):
    return re.sub(r'^\d+\.\s*', '', filename_no_ext)


def track_number(filename_no_ext):
    m = re.match(r'^(\d+)\.', filename_no_ext)
    return int(m.group(1)) if m else None


def _release_year(links):
    for key in ('year', 'date'):
        v = (links.get(key) or '').strip()
        if len(v) >= 4 and v[:4].isdigit():
            return int(v[:4])
    return None


def parse_upcoming_txt(path):
    """upcoming.txt: songs on the release that aren't out yet, one per
    line as "N. Title" (N = its place on the tracklist). They're listed
    greyed out and can't be played. When one comes out, add its
    "N. Title.mp3" and delete its line here."""
    out = []
    if not os.path.isfile(path):
        return out
    with open(path, encoding='utf-8') as fh:
        for line in fh:
            m = re.match(r'^\s*(\d+)\.\s*(.+?)\s*$', line)
            if m:
                # "N. Title | traditional" marks a traditional song (credited
                # "Traditional, arranged by" on its lyrics page)
                title, _, flags = m.group(2).partition('|')
                u = {'num': int(m.group(1)), 'title': title.strip()}
                if 'traditional' in flags.lower():
                    u['traditional'] = True
                out.append(u)
            elif line.strip():
                print(f'  WARNING: {path}: "{line.strip()}" is not "N. Title" - ignoring', file=sys.stderr)
    return out


def classify_release(track_count):
    if track_count >= 7:
        return 'Album'
    if track_count >= 4:
        return 'EP'
    return 'Single'


def parse_links_txt(path):
    links = {}
    if not os.path.isfile(path):
        return links
    with open(path, encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if not line or ':' not in line:
                continue
            key, _, val = line.partition(':')
            links[key.strip().lower()] = val.strip()
    return links


def _hi_w(name):
    """The width of a release's sharpest cover copy, for its srcset."""
    try:
        from PIL import Image
        return Image.open(os.path.join('Images', 'Releases', name + '-hi.webp')).width
    except Exception:
        return 1000


def cover_tint(path):
    """Average colour of a cover, as #rrggbb (None if Pillow is not installed or the file can't be read)."""
    try:
        from PIL import Image
        with Image.open(path) as im:
            r, g, b = im.convert('RGB').resize((1, 1), Image.LANCZOS).getpixel((0, 0))
        return '#%02x%02x%02x' % (r, g, b)
    except Exception:
        return None


def find_art(name):
    for ext in ART_EXTS:
        p = os.path.join('Images', 'Releases', name + ext)
        if os.path.isfile(p):
            return p.replace(os.sep, '/')
    return None


def find_thumb(name):
    for ext in ART_EXTS:
        p = os.path.join('Video Files', 'Thumbnails', name + ext)
        if os.path.isfile(p):
            return p.replace(os.sep, '/')
    return None


def _int_or_none(v):
    try:
        return int(str(v).strip())
    except (TypeError, ValueError):
        return None


def gen_releases():
    audio_dir = 'Audio'
    if not os.path.isdir(audio_dir):
        return []
    releases = []
    for name in sorted(os.listdir(audio_dir)):
        folder = os.path.join(audio_dir, name)
        if not os.path.isdir(folder):
            continue
        if os.path.isfile(os.path.join(folder, '.hidden')):
            continue
        tracks_files = sorted(
            f for f in os.listdir(folder) if f.lower().endswith(AUDIO_EXTS)
        )
        if not tracks_files:
            continue
        tracks = []
        for f in tracks_files:
            base = os.path.splitext(f)[0]
            title = strip_track_prefix(base)
            track = {
                'title': title,
                'file': os.path.join(folder, f).replace(os.sep, '/'),
            }
            num = track_number(base)
            if num is not None:
                track['num'] = num
            # How long the song is, in whole seconds: the album card adds them up ("9 songs · 34 min"). Left out if
            # mutagen cannot read the file.
            try:
                from mutagen import File as _MF
                track['secs'] = int(round(_MF(os.path.join(folder, f)).info.length))
            except Exception:
                pass
            tracks.append(track)
        upcoming = parse_upcoming_txt(os.path.join(folder, 'upcoming.txt'))
        released_nums = {t.get('num') for t in tracks}
        for u in upcoming:
            if u['num'] in released_nums:
                print(f'  WARNING: "{name}" upcoming.txt lists track {u["num"]} ({u["title"]}), '
                      f'but it is already released - remove that line', file=sys.stderr)
        upcoming = [u for u in upcoming if u['num'] not in released_nums]
        art = find_art(name)
        if not art:
            print(f'  WARNING: no cover art found for release "{name}" '
                  f'(looked for Images/Releases/{name}.[webp|png|jpg|jpeg]) - skipping', file=sys.stderr)
            continue
        links = parse_links_txt(os.path.join(folder, 'links.txt'))
        # An explicit release date (links.txt: date: YYYY-MM-DD) drives
        # "latest release" ordering - git history reflects when a file
        # was added to the repo, not when a song actually came out, so
        # it's only a fallback for releases that don't bother setting one.
        sort_val = git_first_added_epoch(folder)
        if links.get('date'):
            try:
                sort_val = datetime.datetime.strptime(links['date'], '%Y-%m-%d').timestamp()
            except ValueError:
                print(f'  WARNING: "{name}" links.txt has an unparseable date '
                      f'"{links["date"]}" (want YYYY-MM-DD) - using file history instead', file=sys.stderr)
        # links.txt "type: Album" (or EP / Single) overrides the track-count
        # guess - e.g. an album with only some of its songs on the site.
        rtype = classify_release(len(tracks))
        if links.get('type'):
            t = links['type'].strip().lower()
            if t in ('album', 'ep', 'single'):
                rtype = {'album': 'Album', 'ep': 'EP', 'single': 'Single'}[t]
            else:
                print(f'  WARNING: "{name}" links.txt type "{links["type"]}" is not Album, EP or Single - ignoring', file=sys.stderr)
        releases.append({
            'name': name,
            'type': rtype,
            'art': art,
            # A sharper copy of the cover for high-resolution screens, if one has been made
            # (Images/Releases/<name>-800.webp). Listed only when the file exists, so the page never asks for a missing one.
            **({'art2x': f'Images/Releases/{name}-800.webp'} if os.path.isfile(os.path.join('Images', 'Releases', name + '-800.webp')) else {}),
            # (and a sharper one still, up to 1200px, for a large cover on a sharp screen - the home page's latest release is drawn up to
            # 560px wide, 1120 device pixels on a Retina screen; made from the PNG as <name>-hi.webp. 2026-12-10)
            **({'art3x': f'Images/Releases/{name}-hi.webp', 'art3w': _hi_w(name)} if os.path.isfile(os.path.join('Images', 'Releases', name + '-hi.webp')) else {}),
            # The cover's average colour, shown in its square while the picture is still loading (a slow connection
            # otherwise shows a black box). Needs Pillow; without it the field is simply left out.
            **({'tint': cover_tint(art)} if cover_tint(art) else {}),
            # The year shown beside the release type ("Album · 2026"): links.txt "year: YYYY" if given, else the
            # year of its "date:" line. Left out when neither is set (no guessing from file history).
            **({'year': _release_year(links)} if _release_year(links) else {}),
            # The full release date (links.txt "date: YYYY-MM-DD"), shown on the card as "June 12, 2026".
            **({'date': links['date'].strip()} if re.match(r'^\d{4}-\d{2}-\d{2}$', (links.get('date') or '').strip()) else {}),
            'apple': links.get('apple'),
            # links.txt "soon: yes": show the "Distributing soon" tag even
            # though some streaming links exist (more services coming).
            **({'soon': True} if links.get('soon', '').strip().lower() in ('yes', 'true', '1') else {}),
            'spotify': links.get('spotify'),
            # More stores (links.txt "youtube music:" / "deezer:"), listed in the card's "Listen on" line after Apple Music and
            # Spotify. Left out when not set.
            **({'ytmusic': links['youtube music']} if links.get('youtube music') else {}),
            **({'deezer': links['deezer']} if links.get('deezer') else {}),
            # links.txt "runtime: 30": about how many minutes the whole album runs, for an album still coming out (its
            # released songs alone would undersell it). The card then says "about 30 min" (owner, 2026-11-24: "say approx
            # 30 minutes is the runtime of My Anima"). Left out when not set; the card adds up the songs instead.
            **({'runtime': int(links['runtime'])} if (links.get('runtime') or '').strip().isdigit() else {}),
            'tracks': tracks,
            **({'upcoming': upcoming} if upcoming else {}),
            '_sort': sort_val,
            '_lead': links.get('featured', 'yes').strip().lower() not in ('no', 'false', '0'),
            '_order': _int_or_none(links.get('order')),
        })
    # Discography order: links.txt "order: N" first (1 = top), then newest
    # date first. The featured "Latest release" (r['featured']) is the first
    # release in that order without "featured: no"; it no longer has to sit
    # at the top of the list.
    releases.sort(key=lambda r: (r['_order'] is None, r['_order'] or 0, -r['_sort']))
    lead = next((r for r in releases if r['_lead']), releases[0] if releases else None)
    for r in releases:
        r['featured'] = r is lead
        del r['_sort'], r['_lead'], r['_order']
        # The release's download, made in the visitor's browser when Download is pressed (album_zip.live_plan): its file
        # name, about how big, and the files that go in it. No ZIP is stored anywhere.
        zp = album_zip.live_plan(r)
        if zp:
            r['zip'] = zp
    return releases


def gen_videos():
    video_dir = 'Video Files'
    if not os.path.isdir(video_dir):
        return []
    videos = []
    for f in sorted(os.listdir(video_dir)):
        path = os.path.join(video_dir, f)
        if not os.path.isfile(path):
            continue
        base, ext = os.path.splitext(f)
        if ext.lower() not in VIDEO_EXTS:
            continue
        txt_path = os.path.join(video_dir, base + '.txt')
        # The .txt beside a video: its YouTube link, and optionally a "year: YYYY" line (the year shown on its card).
        youtube, vyear = None, None
        if os.path.isfile(txt_path):
            with open(txt_path, encoding='utf-8') as fh:
                for line in fh.read().splitlines():
                    line = line.strip()
                    if line.lower().startswith('year:') and line[5:].strip()[:4].isdigit():
                        vyear = int(line[5:].strip()[:4])
                    elif line and not youtube and ':' in line and line.split(':', 1)[0].lower() in ('http', 'https'):
                        youtube = line
        # Without a "year:" line, the year the video was added to the site.
        if not vyear and git_first_added_epoch(path):
            vyear = datetime.datetime.fromtimestamp(git_first_added_epoch(path)).year
        cap = os.path.join(video_dir, 'Captions', base + '.vtt')
        videos.append({
            'title': base,
            'file': path.replace(os.sep, '/'),
            'youtube': youtube,
            **({'year': vyear} if vyear else {}),
            'captions': cap.replace(os.sep, '/') if os.path.isfile(cap) else None,
            **video_secs(path),   # (its length, shown on its row in the Videos list: owner, 2026-12-04)
            'thumb': find_thumb(base),
            # A sharper copy of the thumbnail for high-resolution screens, if one has been made
            # (Video Files/Thumbnails/<name>-1280.webp, the video's own frame at full size); listed only when the file exists.
            **({'thumb2x': f'Video Files/Thumbnails/{base}-1280.webp'} if os.path.isfile(os.path.join('Video Files', 'Thumbnails', base + '-1280.webp')) else {}),
            # (the thumbnail's average colour, shown while it loads, like the album covers)
            **({'tint': cover_tint(find_thumb(base))} if find_thumb(base) and cover_tint(find_thumb(base)) else {}),
            '_sort': git_first_added_epoch(path),
        })
    # Optional Video Files/order.txt: one video title per line, top first.
    # Listed videos come first in that order; the rest follow, newest first.
    order_path = os.path.join(video_dir, 'order.txt')
    order = []
    if os.path.isfile(order_path):
        with open(order_path, encoding='utf-8') as fh:
            order = [l.strip() for l in fh if l.strip()]
    rank = {t: i for i, t in enumerate(order)}
    videos.sort(key=lambda v: -v['_sort'])
    videos.sort(key=lambda v: rank.get(v['title'], len(order)))
    for v in videos:
        del v['_sort']
    return videos




LRC_LINE = re.compile(r'^\[(\d+):(\d+(?:\.\d+)?)\](.*)$')


def parse_lyrics_txt(path):
    """{track number: [lines]} from an album's lyrics.txt ("TRACK N: Title"
    headings, one lyric line per line, blank lines ignored)."""
    if not os.path.isfile(path):
        return {}
    src = open(path, encoding='utf-8').read()
    out = {}
    for m in re.finditer(r'^TRACK (\d+):[^\n]*\n(.*?)(?=^TRACK \d+:|\Z)', src, re.S | re.M):
        lines = [l.strip() for l in m.group(2).splitlines() if l.strip()]
        if lines:
            out[int(m.group(1))] = lines
    return out


def clean_lyric(line):
    """One lyric line as shown everywhere: trimmed, with no punctuation at
    the end of the line (commas, periods, colons, semicolons, ! ? ...), even
    tucked inside a closing quote; first letter capitalised and a lone "i"
    made "I". Punctuation inside the line stays."""
    line = re.sub(r'\s+', ' ', (line or '').strip())
    line = re.sub(r'[.,;:!?\u2026]+(["\u201d\u2019\']?)$', r'\1', line).strip()
    # Conservative casing only: the line's first letter is a capital (after
    # any opening quote or bracket), and a lone "i" (also i'm, i've, i'll,
    # i'd) is "I". Nothing else in the words is changed.
    line = re.sub(r"(?<![\w'\u2019])i(?=(?:['\u2019](?:m|ve|ll|d))?(?![\w'\u2019]))", 'I', line)
    line = re.sub(r'^([^A-Za-z]*)([a-z])', lambda m: m.group(1) + m.group(2).upper(), line)
    return line


def gen_lyrics(releases):
    """Lyrics for each track, keyed by its audio file path.

    Source: a .lrc file with the same name as the MP3 ("01. Song.lrc" next
    to "01. Song.mp3"). Timestamped lines -> synced lyrics the player can
    highlight in real time. Edit the .lrc by hand (or in any LRC editor) to
    fix a line's timing; this script just reads it.
    """
    out = {}
    album_txt = {}
    for rel in releases:
        # links.txt "no-lyrics: 15, 16": those tracks show no lyrics at all
        # (no Lyrics button, no lyrics page), whatever .lrc / lyrics.txt hold.
        skip = set()
        if rel['tracks']:
            lk = parse_links_txt(os.path.join(ROOT, os.path.dirname(rel['tracks'][0]['file']), 'links.txt'))
            skip = {int(n) for n in re.findall(r'\d+', lk.get('no-lyrics', '') or lk.get('no lyrics', ''))}
        for t in rel['tracks']:
            mnum = re.match(r'(\d+)\.', os.path.basename(t['file']))
            if mnum and int(mnum.group(1)) in skip:
                continue
            lrc = os.path.join(ROOT, os.path.splitext(t['file'])[0] + '.lrc')
            if not os.path.isfile(lrc):
                # No timing file: fall back to the album's lyrics.txt
                # ("TRACK N: Title" sections, N = the file's number prefix)
                # and show the words without line-by-line highlighting.
                folder = os.path.dirname(os.path.join(ROOT, t['file']))
                if folder not in album_txt:
                    album_txt[folder] = parse_lyrics_txt(os.path.join(folder, 'lyrics.txt'))
                m = re.match(r'(\d+)\.', os.path.basename(t['file']))
                plain = album_txt[folder].get(int(m.group(1))) if m else None
                plain = [clean_lyric(l) for l in (plain or [])]
                plain = [l for l in plain if l]   # no blank lines or verse breaks
                if plain:
                    out[t['file']] = {'synced': False, 'lines': [[None, l] for l in plain]}
                continue
            lines = []
            for raw in open(lrc, encoding='utf-8').read().splitlines():
                m = LRC_LINE.match(raw.strip())
                text = clean_lyric(m.group(3)) if m else ''
                if text:   # blank lines (verse breaks) are dropped
                    lines.append([round(int(m.group(1)) * 60 + float(m.group(2)), 2), text])
            lines.sort(key=lambda l: l[0])
            if lines:
                out[t['file']] = {'synced': True, 'lines': lines}
        # Songs not out yet: their words from lyrics.txt, under a key of
        # their own (no audio file), so they can be read but not played.
        for u in rel.get('upcoming', []):
            folder = os.path.join(ROOT, os.path.dirname(rel['tracks'][0]['file'])) if rel['tracks'] else None
            if not folder:
                continue
            if folder not in album_txt:
                album_txt[folder] = parse_lyrics_txt(os.path.join(folder, 'lyrics.txt'))
            plain = [clean_lyric(l) for l in (album_txt[folder].get(u['num']) or [])]
            plain = [l for l in plain if l]
            if plain:
                key = f"{os.path.dirname(rel['tracks'][0]['file'])}/{u['num']:02d}. {u['title']} (unreleased)"
                u['lyrics'] = key
                out[key] = {'synced': False, 'lines': [[None, l] for l in plain]}
    return out


def write_json(name, data):
    path = os.path.join(ROOT, name)
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write('\n')
    print(f'Wrote {name}: {len(data)} item(s)')


def touch_sitemap():
    """Bump sitemap.xml's <lastmod> to today whenever content regenerates,
    so it doesn't silently go stale - search engines use it as a signal
    for how often to recrawl."""
    path = os.path.join(ROOT, 'sitemap.xml')
    if not os.path.isfile(path):
        return
    with open(path, encoding='utf-8') as f:
        xml = f.read()
    today = datetime.date.today().isoformat()
    new_xml = re.sub(r'<lastmod>\d{4}-\d{2}-\d{2}</lastmod>', f'<lastmod>{today}</lastmod>', xml, count=1)
    if new_xml != xml:
        with open(path, 'w', encoding='utf-8') as f:
            f.write(new_xml)
        print(f'Updated sitemap.xml lastmod to {today}')


SMALL = {'a', 'an', 'and', 'as', 'at', 'but', 'by', 'for', 'from', 'in', 'nor', 'of', 'on', 'or', 'the', 'to', 'vs', 'via'}
def title_case(t):
    """Every release, song and video title in Title Case (owner, 2026-11-28: "make the actual music and video releases, all be
    forced Title Case"): each word capitalised, short joining words lower case except first and last, all-capital words
    (VCR) and roman numerals left as they are."""
    words = t.split(' '); out = []
    for i, w in enumerate(words):
        core = w.strip('.,?!:;"()\'')
        if core.isupper() and len(core) > 1 or re.fullmatch(r'[IVX]+\.?', core): out.append(w); continue
        lw = w.lower()
        if 0 < i < len(words) - 1 and core.lower() in SMALL and not words[i - 1].endswith(':'): out.append(lw); continue
        out.append(re.sub(r"[a-z]", lambda m: m.group(0).upper(), lw, count=1))
    return ' '.join(out).replace('Ash Stu', 'ash stu')   # (the artist's own name stays lowercase inside a title: "ash stu, Vol. I" - owner, 2026-11-28)


if __name__ == '__main__':
    releases = gen_releases()
    lyrics = gen_lyrics(releases)          # also links each unreleased song to its lyrics
    videos = gen_videos()
    for r in releases:   # (shown in Title Case; matching between files is already done above, on the names as found)
        r['name'] = title_case(r['name'])
        for k in ('tracks', 'upcoming'):
            for t in r.get(k) or []:
                if t.get('title'): t['title'] = title_case(t['title'])
        zp = r.get('zip') or {}
        if zp.get('name'): zp['name'] = zp['name'].replace('Ash Stu, Vol.', 'ash stu, Vol.')   # (the ZIP's own name, as the album's)
        for z in (zp.get('files') or []):
            if z.get('path'): z['path'] = z['path'].replace('Ash Stu, Vol.', 'ash stu, Vol.')   # (the folder inside it; the files on the site keep theirs)
        for z in (zp.get('files') or []):   # (the downloaded songs' own title and album labels too)
            tg = z.get('tag')
            if tg:
                if tg.get('title'): tg['title'] = title_case(tg['title'])
                if tg.get('album'): tg['album'] = title_case(tg['album'])
    for v in videos:
        if v.get('title'): v['title'] = title_case(v['title'])
    write_json('releases.json', releases)
    write_json('lyrics.json', lyrics)
    write_json('videos.json', videos)
    touch_sitemap()
