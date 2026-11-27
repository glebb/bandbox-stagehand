# tone-bench

Measures a BandBox's amps, cabs and knobs for Stagehand's Match amps, and checks the matches on the speaker.
Nothing here is needed to use Stagehand.

## What it needs

- The BandBox on the Mac by USB-C, a guitar (or just its cable) in channel 3, and nothing else talking to the
  speaker: quit Stagehand and the JBL app.
- `ToneBench.app` (`../build-tone-bench.sh`, then `open ../ToneBench.app`): the control channel on a local
  port. macOS asks once to allow Bluetooth for it.
- Python with numpy and scipy, and ffmpeg.
- For the phrase: a cable from an audio interface's output into channel 3 (below).

With `BENCH_INPUT="JBL BandBox Trio"` everything is silent: the bench turns on output to the computer with
direct monitor off (the DI) and reads the speaker's USB feed, whose first channel is the guitar channel after
its tone and its volume. It puts the tone, the volumes and the DI back at the end. Without `BENCH_INPUT` it
listens with the Mac's microphone instead, which works but is loud, slow and needs a quiet room.

## The test signal

There is no way to play a signal into the guitar input without a cable, so the bench uses what the input
already has: the guitar's idle noise. The Precision Drive at full raises it by 44 dB into a steady buzz, the
compressor at ratio 1 adds up to 18 dB more with its Output, and the Precision Drive's Level takes up to 14 dB
off. That is a signal over 32 dB of level, hot enough at the top to saturate every amp.

## The phrase, as rs-tonehost measures (not run yet)

rs-tonehost (rearmed-mods, `tonehost/tone_level.h`) measures a tone with a made-up guitar phrase of half a second
that goes round, a power chord, a softer chord and a soft note dying away, and reads loudness with BS.1770's
K-weighting. A single test signal made its distorted tones about 6 dB too quiet beside clean ones, as a steady
signal doesn't let a clean amp's notes die away the way playing does. `phrase.py` is the same phrase and meter in
Python (`python phrase.py check` compares it with `tone_level.h`, compiled: the same to the sample). Its 0 dB is
tonehost's reference guitar: the phrase at tonehost's default `probe_peak_db`, -12, which tonehost found as loud as
an ordinary player's guitar.

The phrase can't go in without a cable: an audio interface's first output (a UR22's line out 1, say) into the
BandBox's guitar input, channel 3, with `BENCH_OUTPUT` naming the interface. The bench then plays the phrase in
place of the noise, with the Precision Drive off: its level takes the Level knob's steps (-14 to 0 dB) and the
compressor's Output adds up to 18 dB more, as before. A reading is the loudness of two whole rounds.

How hard the phrase reaches the BandBox depends on the interface's output knob, so `cable.py` sets that once:
with the same cable from the output into the input rs-tonehost reads your guitar from (its config's `input`, read,
not changed), it plays the phrase, reads what comes back in tonehost's scale (after its input gain) and keeps the
difference in `data/cable.json`. Then the cable goes from the interface's input to the BandBox, the output knob
left alone: an interface's instrument input and the BandBox's guitar input take the same voltage from a pickup,
so the phrase reaches the BandBox as tonehost's reference guitar would from a guitar.

```bash
python phrase.py check
BENCH_OUTPUT="Steinberg UR22mkII" python cable.py                                  # cable into tonehost's input
export BENCH_OUTPUT="Steinberg UR22mkII" BENCH_INPUT="JBL BandBox Trio"           # cable into channel 3
python measure.py phrase-1 steps amps volume cabs eq
python measure.py phrase-2 transfer
python guitar_level.py --save                                                      # see below
python analyse.py data/phrase-1.jsonl data/phrase-2.jsonl > ../Stagehand/Sources/Shared/SongTones/BandBoxCalibration.swift
../build-match-cli.sh && python verify.py 1 15 22 17
```

`analyse.py` sees from the readings which signal they were made with and won't mix the two. With the phrase, the
cabs and tone knobs are read as loudness too.

## A real guitar's level: `guitar`

`BandBoxCalibration.guitar` is where a guitar being played sits on the tables' input scale. With the noise it is
an estimate (+8 dB). With the phrase it is how much louder or softer your guitar is than tonehost's reference
guitar, and rs-tonehost can record that: `"keep_guitar_s": 600` in its config
(`~/Library/Application Support/RS Re-ARMed/tonehost/config.json`; nothing is kept without it) keeps the last
ten minutes of the guitar as it comes in, after the input gain, and writes them to `guitar.wav` beside the config
when the host quits. Play a song or two in Rocksmith with it, quit, and:

```bash
python guitar_level.py            # or: python guitar_level.py path/to/guitar.wav
python guitar_level.py --save     # into data/guitar.json, which analyse.py puts into BandBoxCalibration.swift
```

It is the K-weighted loudness of the playing, BS.1770's gated loudness so pauses between songs and phrases don't
count, against the reference guitar's. A second figure, by the loudest 50 ms of each 5 s as tonehost's README puts
a guitar's level, comes beside it; if the two are more than 3 dB apart the playing is unlike the phrase and the
first is the one to trust less. Without `data/guitar.json` a phrase run's `guitar` is 0, the reference guitar
itself. The recording is in tonehost's scale, which is why the bench's phrase has to reach the BandBox as tonehost's
reference does (`cable.py`); with the noise the two scales have nothing in common, and `guitar` stays the estimate.

Checked without a speaker only (21 November 2026): `phrase.py check` against `tone_level.h`, `guitar_level.py` on
made-up recordings (the reference with pauses: 0 dB; with a stretch 3 dB louder: +1.8, the power mean). `cable.py`,
the player and the phrase runs haven't been run: no cable into the guitar input yet. On the Trio (27 November
2026) the noise runs still work after these changes, `cabs` and `reference` through to the channel put back; the
first one's USB feed was silent for its first minute and the next one's wasn't, and the reference read 0.03 dB apart
three times over.

## The runs (with the guitar's noise)

```bash
BENCH_INPUT="JBL BandBox Trio" python measure.py usb-1 steps amps volume cabs eq   # ~10 minutes
BENCH_INPUT="JBL BandBox Trio" python measure.py usb-2 transfer                    # ~15 minutes
python analyse.py data/usb-1.jsonl data/usb-2.jsonl > ../Stagehand/Sources/Shared/SongTones/BandBoxCalibration.swift
../build-match-cli.sh
BENCH_INPUT="JBL BandBox Trio" python verify.py 1 15 22 17    # the tones in your Clean, Crunch, Heavy and Lead slots
```

`measure.py` writes a line per reading to `data/`. `analyse.py` makes Stagehand's tables from them.
`verify.py` plays each slot tone's amp and cab and then what Match amps makes of it for eleven game rigs, and
prints how far apart they are: 13 November 2026, within 1 dB for most and 2.8 dB at worst.

## What was learned about the speaker

- The amp's **Volume** is after everything that distorts and is the same on every amp: around 50, 20 is
  −15.6 dB, 100 is +12.1 dB.
- The **Precision Drive** is a clean boost up to at least +62 dB over a guitar's noise: +3.6 dB at Drive 0,
  +44 dB at 100. The **compressor's Output** is 0 to +18 dB, 0.18 dB a step.
- The **cabs** are within 2 dB of each other but for A Bass 8x10 (+3.8) and UK 2550 (−2.2); off is +4.1.
- American Gain Stack and US Metal are nearly the same amp by level and saturation.
- The **USB feed follows** the channel's volume (about 1.8 dB a step up to 8, less above), and also the
  master volume and the computer's playback volume, the wrong way round: with the master at 8 the feed was
  4.8 dB louder than at 16. A run has to leave those alone; the second run here had the playback volume
  turned on the way, 9 dB, and `analyse.py` puts that back from the first run.
- Changing the **pickup setting** mutes the channel for a few seconds.
- The feed clips at 0 dBFS with a hot tone and the channel's volume above about 16.

## What isn't measured

- **A guitar being played.** The tables say what an amp does at an input level; where a real guitar sits on
  that scale is `BandBoxCalibration.guitar`, an estimate (+8 dB over the plain test signal). Too low, and
  every matched tone is a little dirtier than meant; too high, cleaner. The phrase and `guitar_level.py` above
  are the way to measure it; not done yet.
- **The Precision Drive with a guitar's level.** Its gain (+3.6 dB at Drive 0 to +44 at 100) was measured on the
  noise, tens of dB under a guitar; with the phrase it is the same table, and whether the pedal starts to
  distort itself at a high Drive is something a phrase run would show (`steps` reads its Level knob only).
- **The tone knobs in their own bands** (`bandBass`, `bandMid`, `bandTreble`, for folding a game EQ into them)
  are read off the same `eq` readings' third-octave bands, with the noise: 0.04, 0.06 and 0.14 dB a step.
- The compressor's threshold and ratio, the wahs, the gate, Bass Amp past its Drive, Acoustic Amp, Studio Bass.
- The tone knobs' effect on level is the mean of three amps, between 300 Hz and 6 kHz only.
- Whether a matched tone sounds like the game's, side by side. Played with Rocksmith it sounded right (13 November 2026).
