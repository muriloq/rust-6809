# Brickstorm

Development implementation of the approved SG24 game plan. Build with
`python3 tools/build_brickstorm.py`; run host tests with the bootstrap Cargo,
RUSTC and RUSTDOC under `.tools/bootstrap/bin`. Output: `build/brickstorm`.

The disk uses the existing 64 KB all-RAM loader. `RUN "TEST"` starts the game.
Left/Right or Z/X moves; Space/fire serves or releases; Q returns to BASIC;
hold T for the eight-note test. A new press is required after a life or level.
Browser instructions are in `build/brickstorm/browser/index.html`.

Implemented: fixed-point engine, resistance/scoring, independent layout and
loot PRNG state, 32 masks, five pickups, timers, multiball, smooth width changes,
ready/game-over/gate lifecycle, SG24 rendering with per-page row restoration,
scoped DAC access and a bounded bell mixer. No heap or third framebuffer.

Acceptance is incomplete. Do not describe this development build as a finished
30 Hz release. See generated verification reports. Outstanding work includes:

- Optimize and measure full-game worst-case frame time, stack and RAM high water.
- Expand collision tests to the full approved matrix; correct seam/contact
  behavior where multiple normals must be resolved simultaneously.
- Measure and calibrate DAC sample timing to guarantee the 12 ms budget and
  correct pitch; verify output and simultaneous pitches audibly.
- Verify actual joystick-fire input and all keyboard bindings in the emulator.
- Capture pickup/exit scenes and verify the offline browser across viewports.
- Improve HUD layout for large level numbers, multiball attachment offsets,
  and SG24 shared-color-pair priority when objects overlap.

Host generation tests cover levels 1 through 10,000 and large level numbers.
Physical hardware remains unverified.

The first XRoar integration run boots the packaged disk, verifies initial video
page agreement, captures `ready.ppm`, advances ready/play frames, and returns
successfully through Q. Measured ready/play frame costs are 61,032,687 and
43,443,014 slow CPU cycles respectively, failing the approximately 29,830-cycle
30 Hz budget by a wide margin. This is a known blocking performance failure,
not a qualified playable release. The target compiler emits especially costly
code for the per-pixel scene queries and wide arithmetic; both need redesign.
