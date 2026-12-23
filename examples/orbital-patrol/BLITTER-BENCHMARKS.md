# Orbital Patrol sprite blitter A/B — 2026-12-23

Keep the existing specialized assembly renderer. In this full-game workload,
the generic inline-assembly renderer takes 40–47% more rendering cycles and
reduces average frame rate by 19–24%. The default renderer is unchanged.

| Mode | Enemy cap | Specialized FPS | Generic FPS | Generic render cycles |
|---|---:|---:|---:|---:|
| PMODE 3 | 2 | 12.34 | 10.00 | +39.7% |
| PMODE 3 | 5 | 10.34 | 7.83 | +47.1% |
| PMODE 4 | 2 | 12.41 | 9.98 | +40.1% |
| PMODE 4 | 5 | 10.37 | 7.86 | +47.4% |

FPS is simulated CoCo time, calculated from mean complete-frame cycles, rather
than host emulator throughput. Each row averages 145 consecutive gameplay
updates, including entry transitions and changing enemy populations. The
five-enemy runs spend only 20–21 sampled updates at the full cap. During those
updates, specialized/generic FPS is 7.49/5.12 in PMODE 3 and 7.44/5.10 in PMODE 4.
These are Wave 11 stress measurements, not the frame rate of every wave.

The test compares the current size-specific assembly kernels against
Brickstorm's arbitrary-size inline-assembly bitmap kernel through its safe
Rust interface. Both use the same sprite art and ship shift-cache policy.
Orbital repeats each source row on two physical scanlines. The generic adapter
uses two interleaved destination views with pitch 64, making two blitter calls
per sprite. When sprites overlap, it constructs packed-pixel preservation
masks inside the measured frame. The specialized kernels already combine row
repetition and transparency handling. The difference includes these interface
and adaptation costs; it does not isolate assembly instruction throughput.
This does not measure compiled Rust sprites.

Both variants use release `opt-level="s"`, fat LTO, triangle music and the
normal gameplay, erasing, double buffering, HUD copying and field synchronization.
Only the cover is omitted. Benchmark builds omit panic source-location metadata
in both variants: otherwise the full generic game does not fit below `$FE00`.
Loaded game sizes are 44,207/45,205 bytes in PMODE 3 and 44,289/45,285 in PMODE 4
(specialized/generic). The generic renderer adds about 1 KiB and leaves very
little application RAM. This option does not alter normal release builds.

Each run starts from the disk loader, selects Wave 11 through the normal refill
transition, holds fire and alternates Z/X every 18 updates. For each matched
mode and enemy cap, all 145 presented 6 KiB framebuffers and normalized gameplay
markers match byte for byte: 580 paired comparisons, 1,160 total gameplay frames.
Only address fields and the instrumentation progress byte are normalized.
Visible-page write watchpoints during rendering and the cache/stack boundary
guard also pass. A two-cycle NOP calibrates the XRoar master counter at 16 ticks
per CPU cycle; SAM remains at the fixed slow rate. Rendering is timed between
the drawing and render-end markers; complete-frame timing includes simulation,
audio, rendering, synchronization and post-flip HUD copies. Instrumentation
overhead is included in both variants.

[Raw per-frame measurements, hashes and build manifests](benchmarks/blitter-ab-2026-12-23.json)
are retained alongside this report. Reproduce from the repository root:

```sh
for mode in pmode3 pmode4; do
  for backend in specialized generic; do
    python3 tools/build_orbital_patrol.py --mode "$mode" \
      --no-wobble-opening --benchmark-blitter --sprite-backend "$backend" \
      --output "build/orbital-blitter-ab-final/$mode-$backend"
  done
done
python3 tools/benchmark_orbital_blitters.py
```

Use fresh output directories, or pass `--build-root` and `--output` to the
benchmark script. Emulator logs and prepared test disks remain in its output
directory. The generic backend is experimental and currently supports only
PMODE 3/4. It needs the benchmark build's omitted panic locations to fit this
checkout. The results do not establish a ranking for SG24, clipping, other
scenes, a generic kernel with native row repetition, or precomputed masks.
