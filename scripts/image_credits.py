"""Every published picture's own details (owner, 2026-12-26: "ensure all the image metadata is perfect for each image on
the site"). A picture carries nothing about where or on what it was made (place, camera, phone, editing app, upload
codes): those are stripped from every one, keeping only its colour profile and any Content Credentials. A picture whose maker is known names them,
in the words the press kit's downloads already use: creator, credit line ("Photo: Jacci Mace"), copyright ("Photo by
Jacci Mace. Used with permission by ash stu."), title (Untitled: neither photographer named a photo) and year where
known. Run by build-fast.py on every build; `python3 scripts/image_credits.py` alone does the same, and
`--check` lists what is wrong without writing (stress.py links)."""
import json, os, re, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXT = re.compile(r"\.(png|jpe?g|webp)$", re.I)

JACCI = ("Jacci Mace", "Photo")
EMMA = ("Emma Evans", "Photo")
MIA = ("Mia Baker", "Painting")
# (path pattern, maker, title, year, description - none: "ash stu. Photo: <maker>."): the alley shoot's camera dates it
# 27 April 2022 (Profile-6's camera, the day before); the staircase headshot's year is unknown. The site's share card is
# ash stu's own card around her photo, so it keeps its own title.
CREDITS = [
    (r"^Images/social-card\.", JACCI, "ash stu", "2022", None),
    (r"hero-ash-stu-guitar|epk-ash-stu-alley|epk-ash-stu-guitar-door|/view/ash-stu-guitar\.|/view/ash-stu-headshot-3\.|Headshot-3\.png$|press-kit/Ash Stu - Guitar\.png$|^Images/Guitar\.|^Images/hero-bg\.|^Images/Profile-1\.|^Images/Profile-6", JACCI, "Untitled", "2022", None),
    (r"^Images/ash-stu-headshot\.|epk-ash-stu-headshot|/view/ash-stu-headshot\.|press-kit/Ash Stu - Headshot\.png$|email/ash-stu-photo(-12)?\.png$|kit-song-cover-headshot", JACCI, "Untitled", "", None),
    (r"epk-ash-stu-performing|epk-ash-stu-singing|press-kit/Ash Stu - Keyboard\.png$|press-kit/Ash Stu - Headshot-2\.png$|/view/ash-stu-keyboard\.|/view/ash-stu-headshot-2\.|^Images/Profile-2\.", EMMA, "Untitled", "", None),
    (r"somewhere-sometime-moon", MIA, "Untitled (after Méliès's A Trip to the Moon)", "2022",
     "Oil pastel painting of the moon with a rocket in its eye, after Georges Méliès's 1902 film A Trip to the Moon. Painting: Mia Baker."),
]
# (tags a writer adds on its own when it makes a block, which say nothing about the picture)
STRUCT = {"XMPToolkit", "XResolution", "YResolution", "ResolutionUnit", "YCbCrPositioning", "ExifVersion", "ColorSpace",
          "ComponentsConfiguration", "FlashpixVersion", "Orientation", "ApplicationRecordVersion", "CodedCharacterSet", "EnvelopeRecordVersion"}
# (Content Credentials - a signed record of how a picture was made, such as by an image generator - are kept: they
# disclose, they do not expose)
KEEP = {"CBOR", "JUMBF", "Jpeg2000"}
READ = ["-XMP:all", "-EXIF:all", "-IPTC:all", "-GPS:all", "-Photoshop:all", "-MakerNotes:all", "-CBOR:all", "-JUMBF:all",
        "-PNG:Author", "-PNG:Copyright", "-PNG:Description", "-PNG:Title", "-PNG:Comment", "-PNG:Source", "-PNG:Software",
        "-PNG:CreationTime", "-PNG:Disclaimer", "-PNG:Warning", "-File:Comment", "-APP14:all"]


def published():
    out = subprocess.run(["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"], cwd=ROOT, capture_output=True).stdout
    return sorted(p for p in out.decode("utf-8").split("\0") if p and EXT.search(p) and os.path.exists(os.path.join(ROOT, p))
                  and not p.startswith(("node_modules/", "Unpublished assets/")))


def credit_for(path):
    for pat, (who, kind), title, year, desc in CREDITS:
        if re.search(pat, path): return who, kind, title, year, desc
    return None


def wanted(path):
    """The tags this picture should carry, keyed as exiftool -G1 -s reads them back."""
    c = credit_for(path)
    if not c: return {}
    who, kind, title, year, desc = c
    line, rights, desc = kind + ": " + who, kind + " by " + who + ". Used with permission by ash stu.", desc or "ash stu. " + kind + ": " + who + "."
    w = {"XMP-dc:Creator": who, "XMP-dc:Rights": rights, "XMP-photoshop:Credit": line, "XMP-dc:Title": title, "XMP-dc:Description": desc}
    if year: w["XMP-photoshop:DateCreated"] = year
    ext = path.rsplit(".", 1)[1].lower()
    if ext == "png":
        w.update({"PNG:Author": who, "PNG:Copyright": rights, "PNG:Description": desc})
    else:
        w.update({"IFD0:Artist": who, "IFD0:Copyright": rights, "IFD0:ImageDescription": desc})
    if ext in ("jpg", "jpeg"):
        w["IPTC:CodedCharacterSet"] = "UTF8"
        w.update({"IPTC:By-line": who, "IPTC:Credit": line, "IPTC:CopyrightNotice": rights, "IPTC:ObjectName": title})
    return w


def read(paths):
    if not paths: return {}
    r = subprocess.run(["exiftool", "-j", "-G1", "-s", "-a", "-charset", "filename=utf8"] + READ + paths, cwd=ROOT, capture_output=True, text=True)
    out = {}
    for d in json.loads(r.stdout or "[]"):
        src = d.pop("SourceFile")
        out[src] = {k: (", ".join(map(str, v)) if isinstance(v, list) else str(v)) for k, v in d.items()}
    return out


def problems(path, have):
    w = wanted(path)
    extra = sorted(k for k in have if k not in w and k.split(":", 1)[-1] not in STRUCT and k.split(":", 1)[0] not in KEEP)
    wrong = sorted(k for k, v in w.items() if have.get(k) != v)
    return extra, wrong


def write(path):
    w = wanted(path)
    args = ["exiftool", "-q", "-overwrite_original", "-P", "-charset", "filename=utf8", "-all=", "--ICC_Profile:all", "--JUMBF:all"]
    for k, v in w.items():
        g, t = k.split(":", 1)
        g = {"IFD0": "EXIF", "IPTC": "IPTC"}.get(g, g)
        args.append(f"-{g}:{t}={v}")
    subprocess.run(args + [path], cwd=ROOT, check=True)


def run(check=False):
    paths = published()
    have = read(paths)
    bad = [(p, *problems(p, have.get(p, {}))) for p in paths]
    bad = [b for b in bad if b[1] or b[2]]
    if check: return bad
    for p, _, _ in bad: write(p)
    if bad:
        still = [(p, *problems(p, h)) for p, h in read([b[0] for b in bad]).items()]
        still = [s for s in still if s[1] or s[2]]
        if still: raise SystemExit("Picture details could not be set: " + "; ".join(f"{p} {e} {w}" for p, e, w in still))
        print(f"Picture details: set on {len(bad)} picture(s)")
    return []


if __name__ == "__main__":
    if "--check" in sys.argv:
        bad = run(check=True)
        for p, e, w in bad: print(p, "| extra:", ", ".join(e) or "-", "| missing or wrong:", ", ".join(w) or "-")
        sys.exit(1 if bad else 0)
    run()
