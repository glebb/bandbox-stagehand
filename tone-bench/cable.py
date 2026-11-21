"""How hard the bench's reference guitar reaches the BandBox: run once for a cable and an interface's output knob.

    BENCH_OUTPUT="Steinberg UR22mkII" python cable.py [INPUT CHANNEL GAIN_DB]

The bench plays rs-tonehost's reference guitar (phrase.py) out of BENCH_OUTPUT's first output. For tonehost's 0 dB to
be a guitar's 0 dB at the BandBox, the output has to give the voltage a guitar gives, and that is found with the same
cable going into the input tonehost reads the guitar from: what comes back there, after tonehost's input gain, is how
loud the phrase would be in tonehost's scale, which is guitar.wav's. The difference to the reference is saved to
data/cable.json as `trim_db`, and the bench plays the phrase that much hotter or softer from then on.

INPUT, CHANNEL (counted from 0, as tonehost's config counts them) and GAIN_DB are tonehost's: by default its config's
"input", read and not changed (~/Library/Application Support/RS Re-ARMed/tonehost/config.json).

Then leave the interface's output knob where it is and move the cable from its input to the BandBox's guitar input
(channel 3). A guitar input and an interface's instrument input both take what a pickup gives, so the voltage that
reads as the reference on one is the reference on the other."""
import datetime, json, os, sys, time
import numpy as np
import phrase
from audio import OUT, CABLE, Player, Recorder, loudness, round_spread

CONFIG = os.path.expanduser("~/Library/Application Support/RS Re-ARMed/tonehost/config.json")


def tonehost_input():
    try: c = json.load(open(CONFIG)).get("input", {})
    except (OSError, ValueError): c = {}
    return c.get("device"), int(c.get("channel", 0)), float(c.get("gain_db", 0))


if __name__ == "__main__":
    if not OUT: sys.exit("BENCH_OUTPUT: the interface whose first output the cable comes from")
    device, channel, gain = tonehost_input()
    if len(sys.argv) > 3: device, channel, gain = sys.argv[1], int(sys.argv[2]), float(sys.argv[3])
    if not device: sys.exit("no input given and none in tonehost's config")
    print("playing the reference guitar out of %s, recording %s channel %d (+%.1f dB as tonehost does)" % (OUT, device, channel, gain))
    rec, player = Recorder(device, channel), Player(trim=0.0)
    try:
        player.play(0.0)
        time.sleep(0.5)
        x = rec.take(3.0)
    finally:
        player.stop(); rec.close()
    got = loudness(x) + gain
    ref = phrase.reference_loudness()
    if got < ref - 40 or round_spread(x) > 1:
        sys.exit("nothing like the phrase came back (%.1f LUFS, rounds %.1f dB apart): is the cable in, and the input the right one?" % (got, round_spread(x)))
    trim = ref - got
    peak = float(np.abs(phrase.reference(peak_db=phrase.PROBE_PEAK_DB + trim)).max())
    print("came back at %.2f LUFS in tonehost's scale; the reference is %.2f: trim %+.2f dB" % (got, ref, trim))
    if peak > 0.5:
        print("the phrase now peaks at %.0f%% of the output's full scale, and the bench's loudest step adds no more there "
              "(the compressor's Output does it), but turn the output up a little if you can and run this again" % (100 * peak))
    json.dump(dict(trim_db=round(trim, 2), output=OUT, input=device, channel=channel, gain_db=gain,
                   date=datetime.date.today().isoformat()), open(CABLE, "w"), indent=1)
    print("saved to", CABLE)
