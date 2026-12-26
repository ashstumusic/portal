#!/usr/bin/env python3
"""Three photo jobs of 2026-12-03, each made again from an untouched copy kept on this computer in
'Unpublished assets/Press kit originals/' (never from its own output, so rerunning gives the same files).

1. The profile photo, a tad less lit (owner: "the profile photo appears too well lit. make it look a tad more
   natural"): its mid-tones and highlights eased down (a 1.14 gamma on lightness) and its colour 4% quieter. All its
   copies: Images/ash-stu-headshot.png / .webp, the press kit's Headshot.png and its small picture, and the cover
   the kit's songs carry.
2. The two alley photos lit and coloured alike (owner: "make the two alley photos be lit and colored the same. name
   them the same just in sequence"): Guitar-2 (was "Alley Portrait") takes Guitar-1's light, tone by tone, and its
   colour, both measured on him and the wall behind him in each frame - 80% of the way in light, 90% in colour.
   Guitar-1 (was "Guitar in Alley (Wide)") is warmed first (see 2 below).
3. (UNDONE the same day at the owner's word - Keyboard-2 is the original frame again, ungraded.) The two keyboard photos alike ("do the same for the keyboard photos"): Keyboard-2 (was "Live at the Piano") is
   matched to Keyboard (Emma Evans's photo, was "Live at the Keyboard", untouched) in scripts/stage_photos.py, where
   it is made from the original frame.

  python3 scripts/match_photos.py && python3 scripts/stage_photos.py && python3 build-fast.py && python3 scripts/prerender.py
"""
import os, sys
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from photo_grade import natural, match_hist, warm

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'Unpublished assets', 'Press kit originals')
I = lambda *p: os.path.join(ROOT, 'Images', *p)

# 1
# (owner, 2026-12-25: "replace the headshot with this original", then "mimicking that crop pixel for pixel, use this
#  original high resolution": the full 1196px frame, ungraded, cut to the 400px original's square - found by matching
#  the two, x 173-1028, y 32-887, every edge within 0.14px, no turn - and kept at its own 855px, unscaled.)
head = Image.open(os.path.join(SRC, 'profile photo original, full frame (owner, 2026-12-25).jpg')).convert('RGB').crop((173, 32, 1028, 887))
head.save(I('ash-stu-headshot.png'), 'PNG', optimize=True)
head.save(I('press-kit', 'Ash Stu - Headshot.png'), 'PNG', optimize=True)
head.save(I('ash-stu-headshot.webp'), 'WEBP', quality=90, method=6)
head.resize((481, 481), Image.LANCZOS).save(I('embedded', 'epk-ash-stu-headshot.webp'), 'WEBP', quality=86, method=6)
head.resize((800, 800), Image.LANCZOS).save(I('embedded', 'kit-song-cover-headshot.jpg'), 'JPEG', quality=90)   # (the kit songs' cover is the same original too: it had stayed the relit copy - 2026-12-26)
print('profile photo relit:', head.size)

# 2
# (owner, 2026-12-03, later: "normalize the color of all the photos. make the two alley photos not so blue" - Guitar-1's
#  balance moved toward yellow (and a hair toward red): the brick warms, the jeans and the shade lose their blue cast.
#  Guitar-2 then takes that. So every photo in the kit now sits on the warm side of neutral.)
ref = warm(Image.open(os.path.join(SRC, 'alley-1 (kit copy before 2026-12-03 warm).png')).convert('RGB'), 1.0, 8.0)
ref.save(I('press-kit', 'Ash Stu - Guitar.png'), 'PNG', optimize=True)
ref.crop((660, 0, 2196, 1536)).resize((481, 481), Image.LANCZOS).save(I('embedded', 'epk-ash-stu-alley.webp'), 'WEBP', quality=86, method=6)   # (the same square as scripts/kit_photos.py takes)
print('Guitar-1 warmed:', ref.size)
two = match_hist(Image.open(os.path.join(SRC, 'alley portrait (kit copy before 2026-12-03 match).png')).convert('RGB'), ref, 0.8,
                 src_box=(60, 180, 1250, 1300), ref_box=(380, 440, 1300, 1400), kc=0.9)
two.save(I('press-kit', 'Ash Stu - Guitar-2.png'), 'PNG', optimize=True)
two.resize((481, 481), Image.LANCZOS).save(I('embedded', 'epk-ash-stu-alley-portrait.webp'), 'WEBP', quality=86, method=6)
print('Guitar-2 matched to Guitar-1:', two.size)
