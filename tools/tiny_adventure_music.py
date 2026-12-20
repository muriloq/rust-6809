"""Pack the supplied single-pattern Vortex text for the EBDT-derived mixer."""

import re
from pathlib import Path

# Four NTSC horizontal periods, 57 CPU clocks each, per DAC update.
SAMPLE_HZ = 14_318_180 / (16 * 57 * 4)


def compile_score(path: Path) -> str:
    header, pattern = path.read_text().split("[Pattern0]\n")
    if not {"Speed=6", "PlayOrder=L0"} <= set(header.splitlines()):
        raise ValueError("expected a speed-6, single-pattern loop")
    rows = [line.split("|")[2:] for line in pattern.splitlines() if line]
    if len(rows) != 32 or any(len(row) != 3 for row in rows):
        raise ValueError("expected three channels and 32 rows")

    pitches = [0]
    events = []
    for index, row in enumerate(rows):
        event = []
        for column, channel in enumerate(row):
            note, sample, effect = channel.split()
            if effect != "...." or (index % 2 and (note, sample) != ("---", "....")):
                raise ValueError(f"unsupported channel event: {channel}")
            if (note, sample) == ("---", "3...") and column == 2:
                event.append(255)  # EBDT LFSR percussion
            elif (note, sample) == ("---", "...."):
                event.append(0)
            elif re.fullmatch(r"[A-G][#-][0-7]", note) and sample in ("1...", "2..."):
                semitone = "C D EF G A B".index(note[0]) + (note[1] == "#")
                # Scientific pitch notation, with C-4 as middle C.
                midi = 12 + 12 * int(note[2]) + semitone
                step = round(65536 * 440 * 2 ** ((midi - 69) / 12) / SAMPLE_HZ)
                if step not in pitches:
                    pitches.append(step)
                event.append(2 * pitches.index(step))
            else:
                raise ValueError(f"unsupported channel event: {channel}")
        if index % 2 == 0:
            events.append(".byte " + ",".join(map(str, event)))

    return "\n".join([
        "tiny_music_pitch:", ".short " + ",".join(map(str, pitches)),
        "tiny_music_score:", *events, "tiny_music_end:", "",
    ])
