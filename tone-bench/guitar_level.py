"""Where a real guitar sits on the bench's scale: BandBoxCalibration.guitar, from a recording of the player's guitar.

    python guitar_level.py [WAV] [--save]

rs-tonehost keeps the guitar as it comes in when its config has "keep_guitar_s" (rearmed-mods, tonehost/README.md):
the last so many seconds, after the input's gain, in guitar.wav beside the config when the host quits. That is the
scale tonehost's reference guitar is played in, and the bench's 0 dB is that reference guitar (phrase.py) reaching the
BandBox as a guitar would (cable.py). So the player's guitar is, on the bench's scale, how much louder or softer than the
reference it is: K-weighted loudness of the playing (BS.1770's gated loudness, so pauses don't count) against the
reference's. A second figure, by peaks as tonehost's README puts a guitar's level, is printed beside it.

WAV is tonehost's guitar.wav by default. --save writes the result to data/guitar.json, which analyse.py puts into
BandBoxCalibration.swift. Ten minutes of ordinary playing, a song or two in Rocksmith, is a good recording."""
import datetime, json, os, sys
import phrase

TONEHOST = os.path.expanduser("~/Library/Application Support/RS Re-ARMed/tonehost")
HERE = os.path.dirname(os.path.abspath(__file__))


def measure(path):
    x, rate = phrase.read_wav(path)
    if rate != phrase.RATE: raise SystemExit("%s is at %d Hz; the meter is for 48 kHz" % (path, rate))
    seconds = len(x) / rate
    if seconds < 20: raise SystemExit("%s has %.0f s: record more playing (keep_guitar_s)" % (path, seconds))
    playing = phrase.gated_loudness(x)
    ref = phrase.reference_loudness()
    peak = phrase.peaks(x)
    return dict(guitar_db=round(playing - ref, 1), peaks_db=round(peak - (-4 + phrase.PROBE_PEAK_DB), 1),
                loudness=round(playing, 2), reference=round(ref, 2), seconds=round(seconds), file=path,
                date=datetime.date.today().isoformat())


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    path = args[0] if args else os.path.join(TONEHOST, "guitar.wav")
    if not os.path.exists(path):
        sys.exit("no %s: add \"keep_guitar_s\": 600 to tonehost's config.json, play, quit the host (README.md)" % path)
    r = measure(path)
    try: probe = json.load(open(os.path.join(TONEHOST, "config.json"))).get("probe_peak_db", -12)
    except (OSError, ValueError): probe = -12
    print("%s: %d s, the playing at %.1f LUFS, the reference guitar at %.1f" % (r["file"], r["seconds"], r["loudness"], r["reference"]))
    print("guitar = %+.1f dB around the reference guitar (by peaks, %+.1f)" % (r["guitar_db"], r["peaks_db"]))
    if abs(r["guitar_db"] - r["peaks_db"]) > 3:
        print("the two are more than 3 dB apart: the playing is unlike the phrase (long pauses, or very even or very spiky playing)")
    if probe != phrase.PROBE_PEAK_DB:
        print("(tonehost's probe_peak_db is %g here: this player is %+.1f dB from the reference guitar it plays)" % (probe, r["guitar_db"] - (probe - phrase.PROBE_PEAK_DB)))
    if "--save" in sys.argv:
        json.dump(r, open(os.path.join(HERE, "data", "guitar.json"), "w"), indent=1)
        print("saved to data/guitar.json")
