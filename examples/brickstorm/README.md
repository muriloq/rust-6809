# Brickstorm

Rust SG24 brick-breaker for a 64 KB NTSC CoCo 1/2, with a Disk BASIC disk and
local XRoar browser bundle. This remains a development build: sustained 30 Hz
play, physical hardware and browser acceptance are not qualified.

Build: `python3 tools/build_brickstorm.py`. Output: `build/brickstorm`.
Insert `brickstorm.dsk` and type `RUN "TEST"`. Left/Right or Z/X moves, Space/fire
serves or releases, Q returns to BASIC, and held T cycles the eight color notes.
A stage-number screen precedes READY PLAYER ONE; a fresh fire press is required.

Bonus bricks show eight differently colored scanlines. Contents are selected
before play from a separate deterministic loot stream and released on destruction.
Bricks use a dense 14×12 array of kind/hit pairs, with a parallel bonus array.
Collisions query game state, never video memory or a tree.

Positions and velocities use integer Q8 fixed point. Motion uses integer LUTs
and cached Bresenham substeps. Hot cell indexing and rendering use narrow
integer/byte operations; contact products retain 32-bit precision. Regenerate
motion tables with `python3 tools/generate_brickstorm_tables.py`.

Rendering uses two 6,144-byte SG24 pages with separate dirty-rectangle histories,
brick byte templates, partial HUD updates and adaptive sprite repainting. The
ball is always 4×4 physical pixels; isolated paddle-tip pixels are omitted.
A game-local field IRQ schedules presentation and restores its RAM trampoline
and PIA state on exit. No heap or third framebuffer is allocated.

Sound is monophonic: the most recently resolved impact replaces earlier events,
regardless of pitch. Precomputed triangle-based bell samples avoid runtime
synthesis and mixing. DAC playback is bounded to 48 samples and measured below
12 ms; complete audio handling also includes scoped PIA setup/restoration.

All 26 host tests pass. XRoar checks boot, video-memory writes, stable bottom
scanlines, input-driven BASIC return and IRQ/PIA restoration. Read
[OPTIMIZATION-RESULTS.md](OPTIMIZATION-RESULTS.md) for the before/after measurements:
normal play improves from about 10 to 15 updates/s, while the crowded workload
remains around four updates/s. Raw samples and benchmark fixture details are
preserved alongside the report.
