#!/usr/bin/env python3
"""The two stage photos at the keyboard, made from the original frames.

(owner, 2026-12-03: "swap these for the other images you have, they are cropped versions of these. i prefer the
originals".) The page had tight crops of both. The originals (2208 x 1656) are kept on this computer in
'Unpublished assets/Press kit originals/' and never touched:

  stage - blue light.jpg -> epk-ash-stu-piano.webp            (the About ring)
  stage - red light.jpg  -> epk-ash-stu-studio-session.webp   (the About ring)

And one more for the ring (owner, 2026-12-03: "heres an alternate of the profile photo with a wider smirk" - added to
the ring as a ninth photo, beside the profile photo, not in its place):

  fire escape - wider smirk.jpg (1042 x 1042) -> ash-stu-smirk.webp

It is cropped as the profile photo is (owner, 2026-12-03: "crop the two portraits the same"): a 797px square from the
top of the frame, which puts his eyes at the same place in the picture and the same distance apart as in
Images/ash-stu-headshot.webp (within a hundredth or two of the picture's width), so the two match when they trade places.
And it is graded and lit as the profile photo is (owner, 2026-12-03: "colorgrade and light the two the same"): the two
are the same scene in the same framing, so the smirk photo takes the profile photo's colour and light area by area
(see grade_like): its warm, flat grade becomes the profile photo's - gold in the hair, blue in the sky, darker stairs,
even light on the face. Needs OpenCV (python3-opencv) for that step.

The ring's photos are square, so each page copy is the largest square the frame holds - its whole height - placed
so he sits in it as he sits in the frame, with the stage light, the exit sign and the dark room round him. 720px,
since the middle photo is now shown at up to 520. Nothing is drawn on the pictures. Rerunning reproduces the same files.

  python3 scripts/stage_photos.py && python3 build-fast.py && python3 scripts/prerender.py
"""
import os
from PIL import Image, ImageOps
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from photo_grade import match, warm, stage_light

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'Unpublished assets', 'Press kit originals')
EMBED = os.path.join(ROOT, 'Images', 'embedded')

def grade_like(im, ref):
    """im graded and lit as ref is. Both are the same scene in the same framing. Worked in Lab (lightness, green-red,
    blue-yellow): first each channel is given ref's average and spread; then, region by region, what ref has there on
    the whole (each picture blurred until only its broad areas are left: 40px for colour, 60px for light) is put in
    place of what im has there - all of it for colour, a fifth for light; dark things (the stairs) keep their own
    neutral colour. Last, the lightness is given exactly ref's range and contrast (its histogram), so the blacks are
    black and nothing is hazy (owner, 2026-12-03: "looks washed and unnatural" - the first version lifted the shadows
    and let the sky's blue into the stairs). So the hair takes ref's gold, the sky its blue, the skin its tone, while
    every detail and shadow stays im's own."""
    import cv2, numpy as np
    a = cv2.cvtColor(np.asarray(im), cv2.COLOR_RGB2LAB).astype(np.float32)
    b = cv2.cvtColor(np.asarray(ref.convert('RGB').resize(im.size, Image.LANCZOS)), cv2.COLOR_RGB2LAB).astype(np.float32)
    o = a.copy()
    for c in range(3):
        o[..., c] = (a[..., c] - a[..., c].mean()) * (b[..., c].std() / a[..., c].std()) + b[..., c].mean()
    o[..., 0] += 0.2 * (cv2.GaussianBlur(b[..., 0], (0, 0), 60) - cv2.GaussianBlur(o[..., 0], (0, 0), 60))
    w = np.clip((o[..., 0] - 25) / 70, 0, 1)
    for c in (1, 2):
        o[..., c] += w * (cv2.GaussianBlur(b[..., c], (0, 0), 40) - cv2.GaussianBlur(o[..., c], (0, 0), 40))
    x, y = np.clip(o[..., 0], 0, 255).astype(np.uint8), np.clip(b[..., 0], 0, 255).astype(np.uint8)
    hx = np.cumsum(np.bincount(x.ravel(), minlength=256)) / x.size
    hy = np.cumsum(np.bincount(y.ravel(), minlength=256)) / y.size
    lut = np.convolve(np.pad(np.interp(hx, hy, np.arange(256)), 10, mode='edge'), np.ones(21) / 21, mode='valid')
    o[..., 0] = lut[x]
    return Image.fromarray(cv2.cvtColor(np.clip(o, 0, 255).astype(np.uint8), cv2.COLOR_LAB2RGB))


# The eyes (owner, 2026-12-03: "the two photos still are not lit the same. the eyes in particular"). In the smirk photo his
# head is tipped down, so his brow shades both eyes: the sockets are dark and the irises read as black, where the
# profile photo has open light in them and grey-green irises. So the light is put back there by hand, as a retoucher
# would dodge it: the shade in each socket is lifted (a soft-edged oval, dark tones raised most, light ones hardly),
# and each iris - a ring round the pupil, which stays black - is lifted further and given the profile photo's grey-green.
# Places are in the 720px page copy: (x, y) of each iris.
EYES = [(282, 354), (424, 355)]


def light_eyes(im):
    import cv2, numpy as np
    o = cv2.cvtColor(np.asarray(im), cv2.COLOR_RGB2LAB).astype(np.float32)
    h, w = o.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    L = o[..., 0] / 255
    for (ex, ey) in EYES:
        d = np.sqrt(((xx - ex) / 56) ** 2 + ((yy - ey - 2) / 30) ** 2)
        socket = np.clip(1.25 - d, 0, 1) ** 1.5                     # (1 over the eye, fading out to nothing past the socket)
        L = L + socket * 0.4 * (L ** 0.62 - L)
        r = np.sqrt((xx - ex) ** 2 + (yy - ey) ** 2)
        iris = np.clip((12 - r) / 3.5, 0, 1) * np.clip((r - 4.6) / 2.6, 0, 1) * np.clip((yy - ey + 9) / 4, 0, 1)   # (a ring; the lid covers its top)
        L = L + iris * 0.05 * (1 - L)
        o[..., 1] += iris * (123 - o[..., 1]) * 0.9                # (toward grey-green)
        o[..., 2] += iris * (136 - o[..., 2]) * 0.9
    o[..., 0] = L * 255
    return Image.fromarray(cv2.cvtColor(np.clip(o, 0, 255).astype(np.uint8), cv2.COLOR_LAB2RGB))


# THE TWO PORTRAITS, EDITED ALIKE (owner, 2026-12-03: "look intelligently at the two profile photos. every detail. ensure
# they are the same editing wise"). Set side by side at full size they differed in more than grade: the profile photo
# has golden hair, even pink-peach skin with soft highlights, a deep orange collar, a cool white shirt, a soft focus
# and film grain all over; the smirk photo had ash-white hair, orange skin with hot highlights and hard shadows, a
# bright orange collar, a warm white shirt, hard edges and no grain at all. A grade of the whole frame cannot mend
# those one by one, so each part is matched to the same part of the profile photo:
#   1 the frame as a whole, by grade_like (sky, wall, stairs);
#   2 hair, skin and shirt each found in both photos (a rough outline, in the 720px page copy, tightened to the real
#     edge by GrabCut) and given the average colour and spread of colour of that part in the profile photo;
#     (and likewise the orange collar, and the sky, found by their colour; his lips a little pinker);
#   3 the light on the face evened (its broad light-and-shade pulled 40% toward the face's own average), as the
#     profile photo's open shade is, and the eyes lit (light_eyes);
#   4 the focus softened a touch and the profile photo's grain laid over everything, measured from its wall.
PARTS = {   # name: (outline in the profile photo, outline in the smirk photo)
    'hair': ([(130, 300), (120, 200), (150, 110), (230, 50), (330, 35), (450, 60), (540, 110), (600, 190), (610, 260), (590, 300), (560, 330), (545, 290), (520, 230), (420, 225), (300, 240), (215, 250), (185, 300), (190, 340), (160, 330)],
             [(150, 290), (140, 200), (180, 120), (240, 40), (300, 10), (420, 30), (520, 80), (600, 170), (620, 250), (600, 300), (560, 400), (520, 420), (545, 330), (530, 270), (480, 235), (300, 235), (230, 250), (205, 300), (215, 360), (175, 340)]),
    'skin': ([(190, 300), (215, 250), (300, 240), (420, 225), (520, 230), (548, 300), (540, 410), (515, 470), (540, 560), (600, 620), (520, 690), (400, 715), (335, 680), (305, 600), (290, 560), (240, 480), (205, 420)],
             [(215, 330), (230, 250), (300, 235), (480, 235), (530, 270), (545, 330), (535, 400), (520, 440), (545, 520), (630, 600), (560, 660), (440, 690), (350, 670), (315, 600), (300, 560), (250, 470), (225, 400)]),
    'shirt': ([(95, 720), (125, 655), (285, 585), (310, 610), (335, 690), (400, 720), (520, 720), (615, 645), (650, 640), (720, 690), (720, 720)],
              [(105, 720), (130, 660), (300, 585), (320, 610), (350, 680), (440, 700), (560, 670), (640, 610), (720, 650), (720, 720)]),
}


def part_mask(rgb, outline):
    """The part inside a rough outline, tightened to its real edge (GrabCut), as a soft 0..1 mask."""
    import cv2, numpy as np
    h, w = rgb.shape[:2]
    poly = np.zeros((h, w), np.uint8); cv2.fillPoly(poly, [np.array(outline, np.int32)], 1)
    core = cv2.erode(poly, np.ones((25, 25), np.uint8))
    near = cv2.dilate(poly, np.ones((15, 15), np.uint8))
    m = np.where(core == 1, cv2.GC_FGD, np.where(poly == 1, cv2.GC_PR_FGD, np.where(near == 1, cv2.GC_PR_BGD, cv2.GC_BGD))).astype(np.uint8)
    cv2.setRNGSeed(7)
    cv2.grabCut(cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR), m, None, np.zeros((1, 65)), np.zeros((1, 65)), 4, cv2.GC_INIT_WITH_MASK)
    return cv2.GaussianBlur(((m == cv2.GC_FGD) | (m == cv2.GC_PR_FGD)).astype(np.float32), (0, 0), 2.5)


def match_portrait(im, ref):
    import cv2, numpy as np
    ref = ref.convert('RGB').resize(im.size, Image.LANCZOS)
    src, rf = np.asarray(im), np.asarray(ref)
    a = cv2.cvtColor(src, cv2.COLOR_RGB2LAB).astype(np.float32)                              # the smirk photo as it came
    b = cv2.cvtColor(rf, cv2.COLOR_RGB2LAB).astype(np.float32)                               # the profile photo
    o = cv2.cvtColor(np.asarray(grade_like(im, ref)), cv2.COLOR_RGB2LAB).astype(np.float32)  # 1
    masks = {}
    for name, (ref_outline, src_outline) in PARTS.items():                                   # 2
        mb, ma = part_mask(rf, ref_outline), part_mask(src, src_outline)
        masks[name] = ma
        wa, wb = ma > 0.6, mb > 0.6
        part = np.empty_like(a)
        for c in range(3):
            sa, sb = a[..., c][wa], b[..., c][wb]
            k = float(np.clip(sb.std() / max(sa.std(), 1e-3), 0.75, 1.5))
            part[..., c] = (a[..., c] - sa.mean()) * k + sb.mean()
        o += ma[..., None] * (part - o)
    # (two more parts, found by their colour, not an outline: the shirt's orange collar, and the sky - above the wall and
    # between the stairs - which is plain white in the smirk photo as it came and pale blue in the profile photo)
    yy, xx = np.mgrid[0:a.shape[0], 0:a.shape[1]]
    chroma = lambda v: np.hypot(v[..., 1] - 128, v[..., 2] - 128)
    body = lambda ms: np.maximum(ms[0], ms[1]) > 0.3
    ref_body = body([part_mask(rf, PARTS['hair'][0]), part_mask(rf, PARTS['skin'][0])])
    src_body = body([masks['hair'], masks['skin']])
    found = {
        'collar': ((yy > 540) & (b[..., 1] > 150) & (b[..., 2] > 150), (yy > 540) & (a[..., 1] > 146) & (a[..., 2] > 150)),
        'sky': ((b[..., 0] > 190) & (b[..., 2] < 127) & ~ref_body & ((yy < 110) | (xx > 470)), (a[..., 0] > 205) & (chroma(a) < 16) & ~src_body & ((yy < 110) | (xx > 470)) & (masks['shirt'] < 0.3)),   # (not the white building, lower left)
    }
    for name, (wb, wa) in found.items():
        ma = cv2.GaussianBlur(wa.astype(np.float32), (0, 0), 2)
        part = np.empty_like(a)
        for c in range(3):
            sa, sb = a[..., c][wa], b[..., c][wb]
            k = float(np.clip(sb.std() / max(sa.std(), 1e-3), 0.75, 1.5))
            part[..., c] = (a[..., c] - sa.mean()) * k + sb.mean()
        o += ma[..., None] * (part - o)
    lips = np.clip(1.2 - np.sqrt(((xx - 356) / 62.0) ** 2 + ((yy - 511) / 22.0) ** 2), 0, 1) * masks['skin']   # (his lips: pink in the profile photo, orange here)
    o[..., 1] += lips * 4; o[..., 2] -= lips * 7
    skin = masks['skin']                                                                    # 3
    lf = cv2.GaussianBlur(o[..., 0] * skin, (0, 0), 22) / np.maximum(cv2.GaussianBlur(skin, (0, 0), 22), 1e-3)
    o[..., 0] -= skin * 0.4 * (lf - o[..., 0][skin > 0.6].mean())
    out = light_eyes(Image.fromarray(cv2.cvtColor(np.clip(o, 0, 255).astype(np.uint8), cv2.COLOR_LAB2RGB)))
    o = cv2.cvtColor(np.asarray(out), cv2.COLOR_RGB2LAB).astype(np.float32)                  # 4
    x, y = np.clip(o[..., 0], 0, 255).astype(np.uint8), np.clip(b[..., 0], 0, 255).astype(np.uint8)   # (the parts matched one by one had lifted the darks a little: the whole given the profile photo's range of light once more, 70% of the way)
    hx = np.cumsum(np.bincount(x.ravel(), minlength=256)) / x.size
    hy = np.cumsum(np.bincount(y.ravel(), minlength=256)) / y.size
    lut = np.convolve(np.pad(np.interp(hx, hy, np.arange(256)), 10, mode='edge'), np.ones(21) / 21, mode='valid')
    o[..., 0] += 0.7 * (lut[x] - o[..., 0])
    o = cv2.GaussianBlur(o, (0, 0), 0.6)
    wall = (slice(130, 280), slice(10, 150))                                                # (plain wall in both photos)
    fine = lambda x: x - cv2.GaussianBlur(x, (0, 0), 1.5)
    rng = np.random.default_rng(11)
    for c in range(3):
        want, have = fine(b[..., c])[wall].std(), fine(o[..., c])[wall].std()
        g = cv2.GaussianBlur(rng.standard_normal(o.shape[:2]).astype(np.float32), (0, 0), 0.7)
        g = fine(g); g /= g.std()
        o[..., c] += g * float(np.sqrt(max(want ** 2 - have ** 2, 0))) * 0.85
    return Image.fromarray(cv2.cvtColor(np.clip(o, 0, 255).astype(np.uint8), cv2.COLOR_LAB2RGB))


# (original, the square to take: its left edge (top 0, the frame's whole height) or (left, top, side[, page copy's size]), page copy)
PHOTOS = [
    ('stage - blue light.jpg', 552, 'epk-ash-stu-piano.webp'),
    ('stage - red light.jpg', 387, 'epk-ash-stu-studio-session.webp'),
    # (owner, 2026-12-03: "swap this original image out in place of the low res one that is up now" - the page had a
    #  481px copy of a tight crop. This is the original frame, upright (1656 x 2208): the largest square it holds, its
    #  whole width, set so the stage light has room above it and the stool is in below. 1120px, twice the gallery's frame.)
    ('stage - red light, singing.jpg', (0, 330, 1656, 1120), 'epk-ash-stu-portrait.webp'),
    # ('fire escape - wider smirk.jpg', (96, 0, 797), 'ash-stu-smirk.webp'),   # (off the site: owner, 2026-12-03 - its page copy is kept in Unpublished assets/Images)
]

for src, x0, out in PHOTOS:
    im = ImageOps.exif_transpose(Image.open(os.path.join(SRC, src))).convert('RGB')
    x0, y0, s, px = (tuple(x0) + (720,))[:4] if isinstance(x0, tuple) else (x0, 0, im.height, 720)
    t = im.crop((x0, y0, x0 + s, y0 + s)).resize((px, px), Image.LANCZOS)
    if out == 'ash-stu-smirk.webp': t = match_portrait(t, Image.open(os.path.join(ROOT, 'Images', 'ash-stu-headshot.webp')))
    # (owner, 2026-12-03: "make the two alley photos be lit and colored the same ... do the same for the keyboard photos" -
    #  the blue-light frame takes the light and colour of Keyboard-1, Emma Evans's photo, 85% of the way: the room falls to
    #  black round him and the light on him warms. See scripts/match_photos.py.)
    #  (then, "normalize the color of all the photos": what is lit is moved toward yellow, as Keyboard-1's light is)
    #  UNDONE the same day (owner: "keyboard-2 looks like shit"): matching a blue-lit frame to a warm one broke the dark
    #  room into bands and turned the blue lamp purple. Keyboard-2 went back to the original frame. Never match it tone by tone again.
    #  (later that day: "keep polishing keyboard-2 to look like keyboard-1. without pixelating it" - stage_light(): smooth
    #   curves only, in floating point: the room falls to black, the light on him lifts and warms, the lamp stays blue.
    #   Graded at full size first, then reduced, so the small copy is as clean as the large.)
    #  (owner, 2026-12-03: "crop keyboard-2" - with the lamp and the sign gone the left and top of the square were empty
    #   black. K2_CROP is the 1200px square round him and the keyboard, cut after grading so the light falls as before.)
    K2_CROP = (230, 456, 1430, 1656)   # ("center the crop on keyboard 2 better": him and the keyboard together sit mid-frame; before, he stood left of centre)
    if out == 'epk-ash-stu-piano.webp':
        graded = stage_light(im.crop((x0, y0, x0 + s, y0 + s)), lamp=(866, 426, 62, 100), out=[(222, 826, 46, 80)]).crop(K2_CROP)
        t = graded.resize((px, px), Image.LANCZOS)
    t.save(os.path.join(EMBED, out), 'WEBP', quality=86, method=6)   # (no camera details carried over)
    print(src, im.size, '->', out, t.size)
    # (owner, 2026-12-03: "add epk-ash-stu-piano.webp?v=2 to the press kit" - the same square of the blue-light frame at
    #  its true size, 1656 x 1656, as the kit's PNG for download; the page copy above is its small picture on the card)
    if out == 'epk-ash-stu-piano.webp':
        full = graded
        full.save(os.path.join(ROOT, 'Images', 'press-kit', 'Ash Stu - Keyboard-2.png'), 'PNG', optimize=True)
        print(src, '->', 'Images/press-kit/Ash Stu - Keyboard-2.png', full.size)
