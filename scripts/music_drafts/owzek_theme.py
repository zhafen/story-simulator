"""Draft chiptune theme for Owzek, the Guarantor (D minor, 96 BPM, AABA).

A short looping 16-bit-RPG-style character theme, synthesized from scratch
with numpy and the standard-library ``wave`` module: a pulse-wave lead, a
quieter pulse arpeggio for harmony, a triangle walking bass that ticks off
quarter notes like coins being counted onto a ledger, and soft noise ticks
on the off-beats like a pen checking entries. The B section turns to the
relative major (F) for the warmth underneath Owzek's solemnity, then the
last A returns home to D minor so the loop closes cleanly.

Usage::

    python owzek_theme.py OUT.wav

Components
----------
- how: How was a first sketch of music for the Guarantor made?
- how_parent: story_sim_music_drafts
"""

import sys
import wave

import numpy as np

SR = 44100
BPM = 96
BEAT = 60.0 / BPM
BAR_BEATS = 4

NOTE_INDEX = {"C": 0, "C#": 1, "D": 2, "Eb": 3, "E": 4, "F": 5, "F#": 6,
              "G": 7, "G#": 8, "A": 9, "Bb": 10, "B": 11}

# Chord per bar: (root, chord tones as note names with octave for the bass).
CHORDS = {
    "Dm": ["D3", "F3", "A3", "D4"],
    "Bb": ["Bb2", "D3", "F3", "Bb3"],
    "Gm": ["G2", "Bb2", "D3", "G3"],
    "A": ["A2", "C#3", "E3", "A3"],
    "F": ["F2", "A2", "C3", "F3"],
    "C": ["C3", "E3", "G3", "C4"],
}

SECTION_A1 = (["Dm", "Bb", "Gm", "A"], [
    ("A4", 1), ("D5", 1), ("E5", 1), ("F5", 1),
    ("F5", 1.5), ("E5", 0.5), ("D5", 2),
    ("G4", 1), ("Bb4", 1), ("D5", 1), ("E5", 0.5), ("F5", 0.5),
    ("E5", 2), ("C#5", 1), ("A4", 1),
])
SECTION_A2 = (["Dm", "Bb", "Gm", "A"], [
    ("A4", 1), ("D5", 1), ("E5", 1), ("F5", 1),
    ("F5", 1.5), ("E5", 0.5), ("D5", 2),
    ("G5", 1), ("F5", 1), ("E5", 1), ("C#5", 1),
    ("D5", 3), (None, 1),
])
SECTION_B = (["F", "C", "Bb", "A"], [
    ("C5", 1), ("F5", 1), ("A5", 1.5), ("G5", 0.5),
    ("G5", 1), ("E5", 1), ("C5", 2),
    ("D5", 1), ("F5", 1), ("Bb5", 1), ("A5", 0.5), ("G5", 0.5),
    ("A5", 2), ("E5", 1), ("C#5", 1),
])
FORM = [SECTION_A1, SECTION_A2, SECTION_B, SECTION_A2]


def freq(name):
    """Convert a note name like "C#5" to Hertz.

    Components
    ----------
    - how: How is a written note name turned into a pitch in hertz?
    """
    pitch, octave = name[:-1], int(name[-1])
    midi = 12 * (octave + 1) + NOTE_INDEX[pitch]
    return 440.0 * 2 ** ((midi - 69) / 12)


def envelope(n, attack=0.005, release=0.04, decay_to=0.7):
    """Build a short attack/decay/release amplitude curve for n samples.

    Components
    ----------
    - how: How are clicks avoided at the start and end of every synthesized note?
    - how_parent: story_sim_chiptune_voices
    """
    t = np.arange(n) / SR
    env = np.ones(n)
    a = max(1, int(attack * SR))
    r = max(1, min(int(release * SR), n // 2))
    env[:a] = np.linspace(0, 1, a)
    env *= decay_to + (1 - decay_to) * np.exp(-t * 6)
    env[-r:] *= np.linspace(1, 0, r)
    return env


def pulse(f, dur, duty=0.25, vibrato=0.0):
    """Render a pulse (square-family) wave tone with an envelope.

    Components
    ----------
    - how: How is the bright chiptune lead and harmony timbre generated?
    - how_parent: story_sim_chiptune_voices
    """
    n = int(dur * SR)
    t = np.arange(n) / SR
    fm = f * (1 + vibrato * np.sin(2 * np.pi * 5.5 * t) * np.clip(t - 0.15, 0, None))
    phase = np.cumsum(fm) / SR
    wave_ = np.where((phase % 1.0) < duty, 1.0, -1.0)
    return wave_ * envelope(n)


def triangle(f, dur):
    """Render a triangle wave tone with an envelope.

    Components
    ----------
    - how: How is the soft walking-bass timbre generated?
    - how_parent: story_sim_chiptune_voices
    """
    n = int(dur * SR)
    t = np.arange(n) / SR
    wave_ = 2 * np.abs(2 * ((t * f) % 1.0) - 1) - 1
    return wave_ * envelope(n, release=0.03, decay_to=0.85)


def noise_tick(dur, decay=60.0, rng=np.random.default_rng(7)):
    """Render a short decaying noise burst for percussion.

    Components
    ----------
    - how: How is the pen-tick percussion sound made without samples?
    - how_parent: story_sim_chiptune_voices
    """
    n = int(dur * SR)
    t = np.arange(n) / SR
    return rng.uniform(-1, 1, n) * np.exp(-t * decay)


def kick(dur=0.12):
    """Render a soft pitch-dropping thump for downbeats.

    Components
    ----------
    - how: How is the downbeat thump synthesized?
    - how_parent: story_sim_chiptune_voices
    """
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = 110 * np.exp(-t * 25) + 45
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 30)


def mix_in(buf, sig, start, gain):
    """Add a signal into the master buffer at a sample offset.

    Components
    ----------
    - how: How are separate voices layered into one track?
    """
    end = min(len(buf), start + len(sig))
    buf[start:end] += gain * sig[: end - start]


def render():
    """Sequence the AABA form into a mono float buffer.

    Components
    ----------
    - how: How are melody, harmony, bass and percussion laid out over the AABA form?
    """
    bars = sum(len(chords) for chords, _ in FORM)
    total = bars * BAR_BEATS * BEAT
    buf = np.zeros(int(round(total * SR)))
    bar_i = 0
    for chords, melody in FORM:
        sec_start = bar_i * BAR_BEATS * BEAT
        # Lead melody.
        t = sec_start
        for note, beats in melody:
            if note:
                mix_in(buf, pulse(freq(note), beats * BEAT * 0.95, 0.25, 0.006),
                       int(t * SR), 0.22)
            t += beats * BEAT
        for chord in chords:
            bar_t = bar_i * BAR_BEATS * BEAT
            tones = CHORDS[chord]
            # Walking bass: root, third, fifth, octave -- one coin per beat.
            for b in range(4):
                mix_in(buf, triangle(freq(tones[b]), BEAT * 0.85),
                       int((bar_t + b * BEAT) * SR), 0.35)
            # Harmony: eighth-note arpeggio an octave up, quiet 50% pulse.
            arp = [tones[1], tones[2], tones[3], tones[2]] * 2
            for e, note in enumerate(arp):
                up = note[:-1] + str(int(note[-1]) + 1)
                mix_in(buf, pulse(freq(up), BEAT * 0.45, 0.5),
                       int((bar_t + e * BEAT / 2) * SR), 0.06)
            # Percussion: thump on 1 and 3, pen ticks on 2 and 4.
            mix_in(buf, kick(), int(bar_t * SR), 0.5)
            mix_in(buf, kick(), int((bar_t + 2 * BEAT) * SR), 0.3)
            for b in (1, 3):
                mix_in(buf, noise_tick(0.08), int((bar_t + b * BEAT) * SR), 0.12)
            bar_i += 1
    return buf


def write_wav(path, buf):
    """Normalize a float buffer and write it as 16-bit mono 44.1 kHz WAV.

    Components
    ----------
    - how: How is the synthesized buffer saved as a standard audio file?
    """
    buf = buf / max(1e-9, np.max(np.abs(buf))) * 0.89
    data = (buf * 32767).astype("<i2").tobytes()
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(data)


def main():
    """Render the theme to the path given on the command line.

    Components
    ----------
    - how: How is the theme rendered from the command line?
    """
    if len(sys.argv) != 2:
        sys.exit("usage: owzek_theme.py OUT.wav")
    write_wav(sys.argv[1], render())


if __name__ == "__main__":
    main()
