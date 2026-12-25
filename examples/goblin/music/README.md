# Goblin music and narration

Goblin uses the CoCo DAC to play Edvard Grieg's *In the Hall of the Mountain
King* from the supplied MIDI in `examples/goblin/assets/originals`. The
EBDT MIDI parser supplies pitches. The builder selects up to three
simultaneous voices and renders them with a bowed-string wavetable.
The adapted CoCo driver by Murilo Saraiva de Queiroz is distributed under
GPL-3.0-only. See [COPYING](COPYING).

The supplied MIDI has a one-bar lead-in before the first theme. Goblin adds
a PCM noise snare on rows 02, 06, 10, 14, 18, 22, 26 and 30 of the first
32-row phrase, then repeats that grid through the end of the score.
The snare lands once per quarter note on the eighth-note offbeat and
follows the MIDI tempo changes. It plays alongside the three bowed voices,
including on rows without a note onset. The lead-in stays free of snare
on each loop. A replacement MIDI does not inherit these cues.

The Wobblemode field and PMODE4 footer share the DAC schedule. The footer
writes one sample every four scanlines. The driver fades the DAC down before
disk reads and back up after them. The narration is a separate opening path.
FFmpeg converts the supplied recording to mono samples, then the builder
packs them as 4-bit PCM. The opening caption uses
Another Tiny Pixel Font by Alassë Eärfalas, released under CC0-1.0.

On a 64 KiB CoCo, the default narration runs at approximately 7,850 samples
per second. The encoder preserves more high-frequency speech
and gently compresses peaks. Runs of silence stay compressed on disk, then
the opening player expands the PCM into upper RAM and restores the ROM map
before returning to BASIC. The build emits an `opening-voice.wav` preview.
Either score player can use `--no-wide-voice` to build the previous
3,930-sample-per-second narration.

See the [Goblin build and emulator commands](../README.md).

## Compare waveforms and test scanline-rate output

The standard score can use either wavetable. Build the triangle version beside
the standard bowed-string disk to compare the same arrangement and PCM snare:

```sh
python3 tools/build_tiny_adventure.py --waveform triangle \
  --output build/goblin-music-triangle
```

The scanline experiment replaces the score with a premixed test tone at about
491 Hz. Both tone builds use the same pitch and peak DAC levels. Each outputs
192 consecutive samples in both raster phases at a nominal 15.7 kHz.
The experiment leaves gaps between fields and
during disk loads. It retains the opening speech and does not attempt to mix
the full score at scanline rate.

```sh
for wave in triangle bowed-string; do
  out="build/goblin-audio-comparison/$wave"
  python3 tools/build_tiny_adventure.py --scanline-tone --waveform "$wave" --output "$out"
  XROAR="$PWD/build/tiny-adventure-raster-trace/build/src/xroar" \
    python3 tools/test_tiny_adventure_wobble_console_xroar.py --build "$out" \
    --output "$out/verification" --raster-trace "$PWD/$out/verification/fields.bin" --terminal
done
```

The emulator test watches writes to the DAC and checks the exact sample bytes
and timing while the footer is stationary and while it publishes new lines
in each field phase. It checks the digital pixels independently. Each build
also emits a two-second `scanline-tone.wav` with the same DAC levels at a
uniform sample rate for comparing the timbres without the field gaps.

For music in the scanline experiment, build the first theme phrase as a
3.5-second loop. It takes the highest active note, moves it three octaves
above the source bass register, and preserves oscillator phase across
successive visible fields. The DAC holds its previous level through blanking.
The full-score triangle disk above retains the original register, harmony
and PCM percussion at the four-scanline rate.

```sh
python3 tools/build_tiny_adventure.py --scanline-music --waveform triangle \
  --output build/goblin-triangle-1scanline-melody
```

The music build emits a `scanline-phrase.wav` preview. The XRoar check verifies
the note and phase sequence through the loop, the sample timing and raster
pixels during scrolling, and the return to BASIC.
