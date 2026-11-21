"""The guitar a tone is measured with, and the meter, as rs-tonehost has them (rearmed-mods, tonehost/tone_level.h):
a made-up phrase of half a second that goes round (an accented power chord, a softer chord, a soft note dying away),
shaped after recorded dry guitar, and loudness by BS.1770's K-weighting. tonehost plays the phrase at `probe_peak_db`
(-12 by default) in its own scale, the guitar's after its input gain: that is "the reference guitar", a guitar played
as hard as an ordinary player does, and the bench's 0 dB.

    phrase.py check       compares this port with tone_level.h, compiled (needs the rearmed-mods checkout)
    phrase.py wav FILE    writes the reference guitar, ten seconds of it, as a 32-bit float WAV at 48 kHz"""
import os, struct, subprocess, sys, tempfile
import numpy as np
from scipy.signal import lfilter

RATE = 48000
LOOP = 24000            # half a second, which goes round
PROBE_PEAK_DB = -12.0   # tonehost's default probe_peak_db: how hard the reference guitar plays


def _string(loop, hz, at, amp, tau, hold, release):
    parts = [k for k in range(1, 41) if k * hz < 7000]
    length = int((hold + 7 * release) * RATE)
    t = np.arange(length, dtype=np.float64)
    env = np.where(t < 96, t / 96.0, 1.0) * (1 + 0.9 * np.exp(-t / (0.02 * RATE)))
    held = hold * RATE
    env = np.where(t > held, env * np.exp(-(t - held) / (release * RATE)), env)
    s = np.zeros(length)
    for k in parts:
        f = k * hz * np.sqrt(1 + 1e-4 * k * k)
        a = abs(np.sin(k * np.pi * 0.15)) / k / np.sqrt(1 + (f / 900.0) ** 2)
        decay = tau / (1 + 0.3 * (k - 1)) * RATE
        s += a * np.exp(-t / decay) * np.sin(2 * np.pi * f / RATE * t + 1.7 * k * k)
    x = (amp * env * s).astype(np.float32)   # tonehost adds floats into the loop
    start = int(at * RATE)
    np.add.at(loop, (start + np.arange(length)) % LOOP, x)


def phrase():
    """One round of the phrase, float32, its loudest 50 ms 4 dB under full scale (tone_level.h's level_phrase)."""
    loop = np.zeros(LOOP, dtype=np.float32)
    hits = [(0.00, 0, 0.6, 0, 0.14, 0.01, [40, 47, 52]),         # E5
            (0.15, -7.5, 0.5, 0.006, 0.14, 0.01, [55, 59, 64]),  # G B E
            (0.30, -12, 0.25, 0, 0.10, 0.02, [57])]              # A
    for at, db, tau, strum, hold, release, notes in hits:
        for i, n in enumerate(notes):
            _string(loop, 440.0 * 2 ** ((n - 69) / 12), at + i * strum, 10 ** (db / 20), tau, hold, release)
    sq = loop.astype(np.float64) ** 2
    ring = np.concatenate([sq, sq[:2400]])
    sums = np.convolve(ring, np.ones(2400), "valid")[:LOOP:240]
    gain = np.float32(10 ** (-4 / 20) / np.sqrt(sums.max() / 2400))
    return loop * gain


def reference(seconds=None, peak_db=PROBE_PEAK_DB):
    """The reference guitar as tonehost plays it, at `peak_db`; `seconds` of it, or one round."""
    x = phrase() * np.float32(10 ** (peak_db / 20))
    return x if seconds is None else np.tile(x, int(np.ceil(seconds * RATE / LOOP)))[:int(seconds * RATE)]


# The K-weighting of ITU-R BS.1770 at 48 kHz: a high shelf and a high pass, as tone_level.h's level_weigh.
_B = [[1.53512485958697, -2.69169618940638, 1.19839281085285], [1.0, -2.0, 1.0]]
_A = [[1.0, -1.69065929318241, 0.73248077421585], [1.0, -1.99004745483398, 0.99007225036621]]


def weigh(x):
    for b, a in zip(_B, _A): x = lfilter(b, a, x)
    return x


def loudness(x, settle=0):
    """The loudness of `x` in LUFS (of one channel), all of it alike, after `settle` samples for the filter: tonehost's
    meter. For the phrase, take whole rounds of it."""
    y = weigh(np.asarray(x, dtype=np.float64))[settle:]
    return float(-0.691 + 10 * np.log10(np.mean(y ** 2) + 1e-12))


def reference_loudness(peak_db=PROBE_PEAK_DB):
    """The reference guitar's loudness, a round of it after one to settle the filter."""
    return loudness(np.tile(phrase(), 2) * 10 ** (peak_db / 20), settle=LOOP)


def gated_loudness(x, rate=RATE):
    """BS.1770's integrated loudness: 400 ms blocks a quarter apart, those under -70 LUFS left out and then those 10 LU
    under the rest: the playing, not the pauses between. For a recording of a guitar."""
    if rate != RATE: raise ValueError("48 kHz only (the K-weighting's coefficients are for it)")
    y = weigh(np.asarray(x, dtype=np.float64)) ** 2
    n, hop = int(0.4 * RATE), int(0.1 * RATE)
    if len(y) < n: raise ValueError("under 400 ms")
    c = np.concatenate([[0], np.cumsum(y)])
    power = (c[n::hop][:(len(y) - n) // hop + 1] - c[:len(y) - n + 1:hop]) / n
    lufs = -0.691 + 10 * np.log10(power + 1e-20)
    kept = power[lufs > -70]
    if not len(kept): return float("-inf")
    rel = -0.691 + 10 * np.log10(kept.mean()) - 10
    kept = power[(lufs > -70) & (lufs > rel)]
    return float(-0.691 + 10 * np.log10(kept.mean()))


def peaks(x, rate=RATE):
    """How tonehost's README puts a guitar's level: its loudest 50 ms in each 5 s, as dB of full scale, the median of
    those over the recording. The reference phrase is -4 dB there at full scale."""
    win, span = int(0.05 * rate), int(5 * rate)
    sq = np.asarray(x, dtype=np.float64) ** 2
    c = np.concatenate([[0], np.cumsum(sq)])
    ms = (c[win:] - c[:-win]) / win
    tops = [ms[i:i + span].max() for i in range(0, len(ms) - span + 1, span)] or [ms.max()]
    return float(10 * np.log10(np.median(tops) + 1e-20))


def read_wav(path):
    """A WAV's first channel as floats, and its rate: 16-, 24- and 32-bit integer, 32-bit float (tonehost's guitar.wav)."""
    data = open(path, "rb").read()
    if data[:4] != b"RIFF" or data[8:12] != b"WAVE": raise ValueError("not a WAV file")
    i, fmt, body = 12, None, None
    while i + 8 <= len(data):
        tag, size = data[i:i + 4], struct.unpack("<I", data[i + 4:i + 8])[0]
        if tag == b"fmt ": fmt = struct.unpack("<HHIIHH", data[i + 8:i + 24])
        if tag == b"data": body = data[i + 8:i + 8 + size]
        i += 8 + size + (size & 1)
    if not fmt or body is None: raise ValueError("no fmt or data")
    kind, channels, rate, _, _, bits = fmt
    if kind == 0xFFFE: kind = 3 if bits == 32 and b"\x03\x00\x00\x00\x00\x00\x10\x00" in data[:200] else 1
    if kind == 3 and bits == 32: x = np.frombuffer(body, "<f4").astype(np.float64)
    elif bits == 16: x = np.frombuffer(body, "<i2") / 32768.0
    elif bits == 24:
        b = np.frombuffer(body[:len(body) // 3 * 3], np.uint8).reshape(-1, 3)
        x = ((b[:, 0].astype(np.int32) | b[:, 1].astype(np.int32) << 8 | b[:, 2].astype(np.int32) << 16) << 8 >> 8) / 2 ** 23
    elif bits == 32: x = np.frombuffer(body, "<i4") / 2 ** 31
    else: raise ValueError("%d-bit samples" % bits)
    return x[::channels][:len(x) // channels], rate


def write_wav(path, x, rate=RATE):
    x = np.asarray(x, dtype="<f4")
    with open(path, "wb") as f:
        f.write(struct.pack("<4sI4s4sIHHIIHH4sI", b"RIFF", 36 + x.nbytes, b"WAVE", b"fmt ", 16, 3, 1, rate, rate * 4, 4, 32, b"data", x.nbytes))
        f.write(x.tobytes())


def check(rearmed=os.path.expanduser("~/src/rearmed-mods")):
    """This port against tone_level.h itself: the phrase sample for sample and the meter on it."""
    header = os.path.join(rearmed, "tonehost", "tone_level.h")
    prog = r"""#include "%s"
#include <stdio.h>
int main(void) { static float loop[LEVEL_LOOP]; level_phrase(loop); double z[4] = {0}, sum = 0;
  for (int r = 0; r < 2; r++) for (int i = 0; i < LEVEL_LOOP; i++) { double v = level_weigh(z, loop[i] * 0.25118864f); if (r) sum += v * v; }
  fwrite(loop, 4, LEVEL_LOOP, stdout); printf("%%.6f", level_db(sum, LEVEL_LOOP)); return 0; }""" % header
    with tempfile.TemporaryDirectory() as d:
        open(os.path.join(d, "t.c"), "w").write(prog)
        subprocess.run(["cc", "-O2", "-o", os.path.join(d, "t"), os.path.join(d, "t.c"), "-lm"], check=True)
        out = subprocess.run([os.path.join(d, "t")], capture_output=True, check=True).stdout
    c_loop, c_db = np.frombuffer(out[:LOOP * 4], "<f4"), float(out[LOOP * 4:])
    ours = phrase()
    diff = float(np.abs(ours - c_loop).max())
    mine = reference_loudness()
    print("phrase: largest difference %.2e of a peak of %.3f; reference guitar %.3f LUFS here, %.3f in tone_level.h" %
          (diff, np.abs(c_loop).max(), mine, c_db))
    ok = diff < 1e-4 and abs(mine - c_db) < 0.01
    print("same" if ok else "NOT THE SAME")
    return ok


if __name__ == "__main__":
    if sys.argv[1:2] == ["check"]: sys.exit(0 if check(*sys.argv[2:3]) else 1)
    elif sys.argv[1:2] == ["wav"]: write_wav(sys.argv[2], reference(10))
    else: print(__doc__)
