# NitrOS-9 applications in Rust

[benchmarks/os9-apps](../benchmarks/os9-apps) contains seven Rust implementations
of the command-line workloads from [DrPitre's NitrOS-9 application suite].
They build as OS-9 executable modules for the MC6809. The shared Rust code
uses the OS-9 C ABI for startup, file streams, clock access, and memory allocation.

| Module | Implemented behavior |
| --- | --- |
| `uniq` | Consecutive duplicate selection and counts, field and byte skipping, and optional input and output files |
| `dgrep` | Case-insensitive line search, character classes and repetition, count, inverse match, line numbers, and file inputs |
| `ed` | Line addresses and ranges, append/insert/change/delete, move/copy, print, search, substitution, global print/delete, and file operations |
| `cb` | Brace and statement indentation, control blocks, switch labels, comments, quoted literals, and preprocessor lines |
| `lb` | Splits big-endian ROF archives into `X.<name>.r` modules and writes `modlist` with exported symbols |
| `ppc` | Optional line numbers, source pagination, and column-one `page`, `noprint`, and `print` directives |
| `uemacs` | Single-buffer MicroEMACS command set with cursor and word editing, kill/yank, search, file read/write, keyboard macros, and word wrap |

The editors cover a subset of the historical commands. The regular expression
engine supports concatenation, character tests, anchors, and repetition.
It omits capture groups and backreferences. The formatter works on source tokens.
The MicroEMACS workloads use redirected keystrokes and compare saved files.
The Rust editor also has a simple 80-column ANSI display for a terminal
recognized by OS-9. Full terminal negotiation and the historical multibuffer
and window commands are outside this implementation's scope.

The benchmark inputs and original applications come from the pinned
[nitros9-apps] sources. Those sources remain upstream under their own notices.

## Build the standalone modules

Build the local compiler and the OS-9 core sysroot as described in the
[project README](../README.md).

```sh
python3 tools/run_os9_rust_apps.py --output build/os9-rust-apps
```

Copy the resulting modules to an OS-9 CMDS directory and give them execute
permission. The standalone `ppc` reads the OS-9 clock. The default optimization
is `-O2`. Use `--app name` to build selected programs. The linker enforces the
65,535-byte OS-9 module limit. In particular, the unoptimized `ed`
exceeds that limit. Use an optimized build for it.

## Run the original fixtures

Provide a checkout of [6809-c-benchmarks] at
`543c704dfa064e6e43d9062a7da8004849dbb236`, with its NitrOS-9 application
environment built per the upstream README.

```sh
python3 tools/run_os9_rust_apps.py \
  --suite /path/to/6809-c-benchmarks \
  --output build/os9-rust-fixtures \
  --optimization 2 --optimization s --optimization z
```

This uses the pinned guest runner and fixtures. It loads the Rust modules in
NitrOS-9 Level 2 under Pico-Thing USIM and checks stdout plus saved text and binary
files. A fixed clock is compiled into the fixture build of `ppc` to match the
published page headers. The runner writes the module hashes and build settings
to `build-manifest.json`, the case outcomes to `fixtures.json`, and the test disk
and console log to `guest/build/os9-apps/`. Use a new output directory for
each run.

[DrPitre's NitrOS-9 application suite]: https://drpitre.github.io/6809-c-benchmarks/applications.html
[nitros9-apps]: https://github.com/nitros9project/nitros9-apps/tree/40fe3b20a756e93c78d5b5a81490fb8bc2c4901b
[6809-c-benchmarks]: https://github.com/DrPitre/6809-c-benchmarks/tree/543c704dfa064e6e43d9062a7da8004849dbb236
