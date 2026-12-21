# Goblin music and narration

Goblin uses the CoCo DAC to play Edvard Grieg's *In the Hall of the Mountain
King* from the supplied MIDI in `tiny_adventure/assets/originals`. The
EBDT MIDI parser supplies pitches. The builder selects up to three
simultaneous voices and renders them with a bowed-string wavetable.
The adapted CoCo driver by Murilo Saraiva de Queiroz is distributed under
GPL-3.0-only. See [COPYING](COPYING).

The supplied MIDI has a one-bar lead-in before the first theme. In that
first 32-row phrase, Goblin adds a PCM noise snare on rows 02, 06, 10, 14,
18, 22, 26 and 30. The snare plays alongside the three bowed voices and
also fires on the marked rows with no note onset. The cues play again
when the whole score loops. A replacement MIDI does not inherit the
opening phrase's cue grid.

The Wobblemode field and PMODE4 footer share the DAC schedule. The footer
writes one sample every four scanlines. The driver fades the DAC down before
disk reads and back up after them. The narration is a separate opening path.
FFmpeg converts the supplied recording to mono samples, then the builder
packs them as 4-bit PCM at 3,930 samples per second. The opening caption uses
Another Tiny Pixel Font by Alassë Eärfalas, released under CC0-1.0.

See the [Goblin build and emulator commands](../README.md).
