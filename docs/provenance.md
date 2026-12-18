# Source provenance

- Rust sources: rust-lang/rust revision recorded in `toolchain.lock.json`; Rust's MIT/Apache licenses remain in the downloaded source tree. Local changes are distributed as `patches/rustc-mc6809.patch`.
- LLVM-MC6809: Mark Murray's fork, pinned December 4 snapshot. LLVM/Clang/compiler-rt use Apache-2.0 with LLVM exceptions. Downloaded toolchain bundles retain their supplied licenses and runtime provenance notices.
- `patches/llvm-mc6809-rust.patch`: local integer legalization fixes for non-power-of-two widths exposed by compiling Rust core. Permanent minimal LLVM IR regressions are in `tests/compiler/odd-width.ll`.
- XRoar: official unmodified 1.13.1 release, GPL-3.0-or-later, built separately under the requested prefix.
- `tools/ebdt_disk.py`: four disk writer/reader functions reused from `/home/muriloq/ebdt/CoCo/port/cas_to_dsk.py`, revision `629819e6fabc2e5091dc02f315d3b122c7bbabfe`.
- `tools/coco.py`: GDB remote-protocol and XRoar execution approach adapted from EBDT's `CoCo/port/test_xroar_cassette.py` at the same revision. Packet validation, target register discovery, isolation, and failure collection are adapted for compiler regressions.
- Test bodies in this repository are new. No upstream Rust test harness or third-party run-pass cases have been imported.
- OS-9 structural probes use the selected LLVM fork's `tools/os9-module-check` in place; its source and licensing remain in the pinned download. The OS-9 setup script builds a minimal boot disk locally from pinned NitrOS-9 sources; generated distributions are not checked into the repository.

No CoCo firmware ROMs are included.

- OS-9 execution dependencies: `nitros9project/nitros9`, `nitros9project/toolshed`, and `robert-belleman/lwtools`, each pinned with archive hashes under `toolchain.lock.json:os9`. Their downloaded trees retain their upstream licenses. The LWTOOLS mirror was used because the official release endpoint failed TLS validation and its HTTP endpoint returned HTML; certificate checking was not disabled. These tools build/package the OS, while LLVM-MC6809 continues to assemble/link generated Rust programs.

- CoCo 3 firmware and archived Tandy OS-9/NitrOS-9 media: Color Computer Archive, exact URLs/members/checksums under `toolchain.lock.json:coco3_media`. Only manifests and local preparation code are committed. The beta CC3Go path adaptation retains original/patched hashes in its build-info file. The Level III upgrade kit is retained locally as unavailable evidence, never counted as a booted OS.

- Benchmark C kernels and Python algorithm oracles are independent implementations written for this repository. No source from the referenced 6809 C benchmark collections was imported. They are not official benchmark-suite ports or scores.
- CMOC 0.1.102 is built from Pierre Sarrazin's pinned source archive (SHA-256 and URL under `toolchain.lock.json:benchmarks`). Its GPLv3 and per-file exceptions remain in the ignored local source tree; its separately licensed usim subtree is not used for execution. Optional Ubuntu x86-64 Flex/Bison packages are extracted locally with pinned checksums, without installing system packages. Compiler/runtime binaries and firmware remain local build artifacts.
- Native combination probes and LLVM C benchmark kernels use the pinned Clang frontend followed by the project's patched LLVM-MC6809 `llc`, rather than the bundled Clang executable's unpatched embedded code generator. Per-configuration logs retain both commands and generated IR/assembly. Benchmark evidence also retains source snapshots, actual compiler/emulator/firmware hashes, and the toolchain lock.

- Optional HashMap uses vendored hashbrown 0.17.1 under MIT OR Apache-2.0.
  Source files are unmodified; the minimal manifest disables dependencies and
  selects an explicit application hasher. ORIGIN.json records hashes, including
  verification against the cached upstream .crate archive. Licenses are retained.
- The DECB sequential filesystem and firmware-call shim are original code. The
  disk geometry/FAT/directory and DSKCON interfaces are documented in
  [Disk BASIC Unravelled II](https://techheap.packetizer.com/computers/coco/unravelled_series/disk-basic-unravelled.pdf).
  No BASIC ROM source is copied into the runtime.

- BASIC service/IRQ/FIRQ wrappers are original `.S` implementations based on
  public vector addresses and the documented CoCo memory/PIA interfaces; see
  [interfaces and references](interrupts-and-drivers.md). No ROM body is copied.
- The optional input-test XRoar is built separately from the pinned GPL-3.0-or-later
  source, with its original license files retained under `build/xroar-input/source`.
  `tools/setup_input_devices.py` and `patches/xroar-input-devices.patch` reproduce
  the keyboard/joystick stimulus adapter; it leaves guest instructions, RAM and
  event timing unchanged. The requested normal XRoar installation is untouched.

- `crates/coco-runtime/vendor/libm`: unmodified libm 0.2.16 from the pinned Rust/compiler-builtins source, MIT; per-file fingerprints and revision are in `VENDORED.json`. Host/library Cargo builds do not require the ignored `.sources` tree.
