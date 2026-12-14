"""Make Sounds/mellotron-flute.mp3, the site's interface sounds (owner, 2026-12-13: "make all the sounds be from a mellotron
flute section"): fifteen keys of the Mellotron MKII flute - one pentatonic scale, G2 E5 in steps (G A C D E) - one second each
with .25s of silence between, levelled to one loudness, each starting already at full voice (its slow tape swell cut). shared/kinetic.js plays them (see "HAPTICS + OPTIONAL INTERFACE SOUNDS").

Source: "MKII Flute.sf2" from the Redtron SE SoundFont set (Redtron_SE.zip). Needs ffmpeg.
  python3 scripts/make_ui_flute.py "/path/to/MKII Flute.sf2"
"""
import array, math, os, struct, subprocess, sys, tempfile, wave

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
NOTES = ['G2', 'A2', 'C3', 'D3', 'E3', 'G3', 'A3', 'C4', 'D4', 'E4', 'G4', 'A4', 'C5', 'D5', 'E5']   # (kinetic.js counts on this order: FLUTE_N, CHORDS)
LEN, GAP, LEVEL = 1.0, 0.25, 8000

def chunks(b, off, end):
    while off < end:
        cid = b[off:off + 4]; sz = struct.unpack('<I', b[off + 4:off + 8])[0]; yield cid, off + 8, sz; off += 8 + sz + (sz & 1)

def read_sf2(path):
    b = open(path, 'rb').read(); assert b[:4] == b'RIFF' and b[8:12] == b'sfbk', 'not a SoundFont'
    smpl = shdr = None
    for cid, o, sz in chunks(b, 12, len(b)):
        if cid == b'LIST':
            for c2, o2, s2 in chunks(b, o + 4, o + sz):
                if c2 == b'smpl': smpl = o2
                if c2 == b'shdr': shdr = (o2, s2)
    heads = {}
    o, sz = shdr
    for i in range(sz // 46 - 1):
        r = b[o + i * 46:o + i * 46 + 46]
        start, end, _, _, rate = struct.unpack('<IIIII', r[20:40])
        heads[r[:20].split(b'\0')[0].decode('latin1')] = (start, end, rate, struct.unpack('<b', r[41:42])[0])
    return b, smpl, heads

def main(src):
    b, so, heads = read_sf2(src)
    out = bytearray(); sr = None
    for n in NOTES:
        start, end, rate, corr = heads['flute' + n]; assert corr == 0; sr = sr or rate; assert rate == sr
        a = array.array('h'); a.frombytes(b[so + start * 2:so + end * 2])
        # (each note starts where its tape has already swelled to 70% of its loudness, after a 4ms fade-in: the flute's own
        # attack took 50-150ms to reach half volume, so a short button note felt late - owner, 2026-12-13, "make all of the
        # noises more responsive")
        win = int(sr * .005); env = [max(abs(x) for x in a[k:k + win]) for k in range(0, int(sr * .6), win)]; pk = max(env)
        cut = max(0, next(k for k, v in enumerate(env) if v >= pk * .7) * win - int(sr * .004))
        seg = a[cut:cut + int(sr * LEN)]
        nfi = int(sr * .004)
        for k in range(nfi): seg[k] = int(seg[k] * k / nfi)
        on = 0
        rms = math.sqrt(sum(x * x for x in seg[on:on + int(sr * .3)]) / int(sr * .3)); gk = LEVEL / rms
        seg = array.array('h', [max(-32767, min(32767, int(x * gk))) for x in seg])
        nf = int(sr * .06)
        for k in range(nf): seg[-nf + k] = int(seg[-nf + k] * (1 - k / nf))
        out += seg.tobytes() + bytes(int(sr * GAP) * 2)
    tmp = os.path.join(tempfile.mkdtemp(), 'flute.wav')
    w = wave.open(tmp, 'wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes(bytes(out)); w.close()
    dst = os.path.join(ROOT, 'Sounds', 'mellotron-flute.mp3'); os.makedirs(os.path.dirname(dst), exist_ok=True)
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', tmp, '-ac', '1', '-ar', str(sr), '-c:a', 'libmp3lame', '-b:a', '56k', dst], check=True)
    print('wrote', dst, os.path.getsize(dst), 'bytes')

if __name__ == '__main__':
    main(sys.argv[1])
