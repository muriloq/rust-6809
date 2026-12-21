# Goblin music and narration

Goblin uses the CoCo DAC to play Edvard Grieg's *In the Hall of the Mountain
King* from the supplied MIDI in `tiny_adventure/assets/originals`. The
EBDT MIDI parser supplies pitches. The builder selects up to three
simultaneous voices and renders them with a bowed-string wavetable.
The adapted CoCo driver by Murilo Saraiva de Queiroz is distributed under
GPL-3.0-only. See [COPYING](COPYING).

The Wobblemode field and PMODE4 footer share the DAC schedule. The footer
writes one sample every four scanlines. The driver fades the DAC down before
disk reads and back up after them. The narration is a separate opening path.
FFmpeg converts the supplied recording to mono samples, then the builder
packs them as 4-bit PCM at 3,930 samples per second. The opening caption uses
Another Tiny Pixel Font by Alassë Eärfalas, released under CC0-1.0.

See the [Goblin build and emulator commands](../README.md).
