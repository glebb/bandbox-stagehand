"""Records the speaker and measures what it plays: level, and level by third-octave band. The input is
BENCH_INPUT: the Mac's microphone by default, or "JBL BandBox Trio" for the speaker's own USB feed (its
first channel is the guitar channel after its tone and its volume, with output to the computer on).

With BENCH_OUTPUT, the name of an audio interface whose first output is cabled into the BandBox's guitar input, the
bench plays rs-tonehost's reference guitar (phrase.py) into the amps and reads loudness as tonehost does, in place of
the guitar's own noise and the quiet fifth of its frames."""
import json, subprocess, os, re, tempfile, threading, time
import numpy as np
from scipy.signal import welch
import phrase

MIC = os.environ.get("BENCH_INPUT", "MacBook Air Microphone")
BANDS = [80 * 2 ** (i / 3) for i in range(22)]   # 80 Hz … 10 kHz


class Recorder:
    """The input, recorded all the time by one ffmpeg, so a measurement doesn't wait for the device to open."""

    def __init__(self, device=None, channel=0):
        self.p = subprocess.Popen(["ffmpeg", "-hide_banner", "-loglevel", "error", "-f", "avfoundation", "-i", ":" + (device or MIC),
                                   "-af", "pan=mono|c0=c%d" % channel, "-ar", "48000", "-f", "s32le", "pipe:1"], stdout=subprocess.PIPE)
        self.lock, self.chunks, self.total = threading.Lock(), [], 0
        threading.Thread(target=self._read, daemon=True).start()

    def _read(self):
        while True:
            data = self.p.stdout.read(4800 * 4)
            if not data: return
            with self.lock:
                self.chunks.append(np.frombuffer(data, dtype="<i4").astype(np.float64) / 2 ** 31)
                self.total += len(self.chunks[-1])
                while len(self.chunks) > 200: self.chunks.pop(0)

    def take(self, seconds):
        """The next `seconds` of sound, from now."""
        with self.lock: start = self.total
        need = start + int((seconds + 0.25) * 48000)   # a quarter second for what was already on its way
        deadline = time.time() + seconds + 10
        while True:
            with self.lock:
                if self.total >= need:
                    x = np.concatenate(self.chunks)
                    return x[-int(seconds * 48000):]
            if time.time() > deadline or self.p.poll() is not None: raise IOError("the recording stopped")
            time.sleep(0.05)

    def close(self): self.p.terminate()


_recorder = None


def record(seconds):
    """`seconds` of the input from now, as floats at 48 kHz."""
    global _recorder
    if _recorder is None: _recorder = Recorder()
    return _recorder.take(seconds)


def db(x): return 10 * np.log10(np.maximum(x, 1e-20))


def frames(x, lo=300, hi=6000, n=2048):
    """Power between `lo` and `hi` Hz in each frame of `n` samples (half overlapped)."""
    w = np.hanning(n)
    k = np.fft.rfftfreq(n, 1 / 48000)
    keep = (k >= lo) & (k < hi)
    out = []
    for i in range(0, len(x) - n, n // 2):
        s = np.fft.rfft(x[i:i + n] * w)
        out.append((np.abs(s[keep]) ** 2).sum() * 2 / (w ** 2).sum() / n)
    return np.array(out)


def level(x, lo=300, hi=6000):
    """Level in dBFS between `lo` and `hi` Hz, where the speaker plays and the room's rumble and the
    guitar's hum don't. It is the quiet fifth of the 43 ms frames, so a door, a voice or typing on
    the Mac doesn't count: for a steady noise that is within 0.3 dB of the mean."""
    return float(db(np.percentile(frames(x, lo, hi), 20)))


def steadiness(x, lo=300, hi=6000):
    """The median frame over the quiet fifth, dB: about 0.3 for a steady noise, more with other sounds in it."""
    p = frames(x, lo, hi)
    return float(db(np.median(p)) - db(np.percentile(p, 20)))


def bands(x):
    """Level in each third-octave band of BANDS, dBFS."""
    f, p = welch(x, 48000, nperseg=16384)
    return np.array([db(p[(f >= c / 2 ** (1 / 6)) & (f < c * 2 ** (1 / 6))].sum() * (f[1] - f[0])) for c in BANDS])


USB = "BandBox" in MIC


def crest(x): return float(20 * np.log10(np.abs(x).max() / np.sqrt((x ** 2).mean())))


# The phrase: played out of BENCH_OUTPUT, at dB around the reference guitar (0: as hard as tonehost's reference plays).
OUT = os.environ.get("BENCH_OUTPUT")
PHRASE = bool(OUT)
HERE = os.path.dirname(os.path.abspath(__file__))
CABLE = os.path.join(HERE, "data", "cable.json")


def output_index(name):
    """CoreAudio's index for the output device whose name or UID has `name` in it, as ffmpeg's audiotoolbox lists them."""
    out = subprocess.run(["ffmpeg", "-hide_banner", "-f", "lavfi", "-i", "anullsrc=r=48000:cl=mono", "-t", "0.01",
                          "-f", "audiotoolbox", "-list_devices", "true", "-"], capture_output=True, text=True).stderr
    for line in out.splitlines():
        m = re.search(r"\[(\d+)\]\s+(.*)$", line)
        if m and "AudioToolbox" in line and name.strip().lower() in m.group(2).lower(): return int(m.group(1))
    raise IOError("no output device %r; ffmpeg lists:\n%s" % (name, out))


def cable_trim():
    """dB to add at the output so the reference guitar reaches the BandBox as hard as from a guitar: from cable.py."""
    try: return json.load(open(CABLE))["trim_db"]
    except (OSError, ValueError, KeyError): return 0.0


class Player:
    """The reference guitar going round out of BENCH_OUTPUT's first output, at `db` around the bench's 0 dB."""

    def __init__(self, device=None, trim=None):
        self.index = output_index(device or OUT)
        self.trim = cable_trim() if trim is None else trim
        self.p, self.db = None, None
        self.dir = tempfile.mkdtemp(prefix="tone-bench-")

    def play(self, db=0.0):
        if self.p and self.p.poll() is None and self.db == db: return
        self.stop()
        x = phrase.reference(peak_db=phrase.PROBE_PEAK_DB + db + self.trim)
        if np.abs(x).max() >= 0.99:
            raise ValueError("the phrase at %+.1f dB clips the output: turn the interface's output up and run cable.py again" % db)
        path = os.path.join(self.dir, "phrase.f32")
        x.astype("<f4").tofile(path)
        self.p = subprocess.Popen(["ffmpeg", "-hide_banner", "-loglevel", "error", "-f", "f32le", "-ar", "48000", "-ac", "1",
                                   "-stream_loop", "-1", "-i", path, "-f", "audiotoolbox", "-audio_device_index", str(self.index), "-"],
                                  stdin=subprocess.DEVNULL)
        self.db = db
        time.sleep(0.3)   # the device opening

    def stop(self):
        if self.p and self.p.poll() is None:
            self.p.terminate(); self.p.wait(5)
        self.p = None

    close = stop


def loudness(x):
    """The loudness of the last two rounds of the phrase in `x`, LUFS, as tonehost reads a tone: the K-weighting of
    BS.1770 over whole rounds, so it doesn't matter where the recording starts in the phrase."""
    n = 2 * phrase.LOOP
    return phrase.loudness(x, settle=max(len(x) - n, 0))


def round_spread(x):
    """How far apart the last two rounds are, dB: about 0 for a tone that has settled."""
    y = phrase.weigh(np.asarray(x, dtype=np.float64))[-2 * phrase.LOOP:] ** 2
    a, b = y[:phrase.LOOP].mean(), y[phrase.LOOP:].mean()
    return float(abs(db(a) - db(b)))
