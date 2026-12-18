# Third-party components

The root MIT OR Apache-2.0 license covers original rust-coco code. It does not
replace third-party licenses or notices. See [source provenance](docs/provenance.md).

| Component | License / notices |
|---|---|
| Rust compiler and library sources | MIT OR Apache-2.0; upstream COPYRIGHT and LICENSES files |
| LLVM/Clang | Apache-2.0 WITH LLVM-exception; upstream LICENSE.TXT |
| libm 0.2.16 | MIT; `crates/coco-runtime/vendor/libm/LICENSE.txt` and source notices |
| hashbrown, critical-section, portable-atomic/util | MIT OR Apache-2.0; license files beside each vendored manifest |
| embedded-graphics-core, az | MIT OR Apache-2.0; license files beside their manifests |
| byteorder | MIT OR Unlicense; vendored license files |
| Berkeley SoftFloat | BSD-3-Clause; `runtime/softfloat/COPYING.txt` |
| XRoar | GPL-3.0-or-later; installed separately, excluded from SDK archives |

Firmware ROMs, OS-9/Tandy disks, FPO9/Float09 and the native MC6809 runtime
bundle are excluded from release archives. The pinned external runtime bundle
has its own `share/doc/mc6809/MC6809-Third-Party.md`, including unresolved
provenance/license notices. `rust-coco install-runtime` retrieves that upstream
bundle separately with checksum verification; it does not relicense it.

Prebuilt SDKs retain Rust/LLVM license texts and notices. Their target sysroot
contains pure Rust core/alloc only; native compiler helpers are generated locally
after the external runtime is installed. Source archives include local patches
and the lock file identifying corresponding upstream compiler sources.
