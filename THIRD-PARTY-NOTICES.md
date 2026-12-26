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
| Udzu 3×3 microfont | Public-domain dedication; `crates/coco-graphics/fonts/udzu/LICENSE.txt` |
| Another Tiny Pixel Font (Alassë Eärfalas) | CC0-1.0; `crates/coco-graphics/fonts/another-tiny/LICENSE.txt` |
| Tiny5 Mono (The Tiny5 Project Authors) | OFL-1.1; `crates/coco-graphics/fonts/tiny5-mono/OFL.txt` |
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

Imported font tables and derived bitmap data keep their own licenses; the
MIT OR Apache-2.0 license applies to original code. The optional `fonts`
feature exposes the imported tables. `fonts/sources.json` pins the exact inputs.
Demo disks retain `OFL.TXT` and `FONTS.TXT`; these files consume no application RAM.

### Pixel It! demo assets (separate from library fonts)

`examples/compiled-tour/fonts/pixel-it/` contains the original 5x4, 5x5 and
7x5 ZIPs by Maria Beatrice Barberis / Domus Vestae LLC (NOW IN TIME), from
https://nowintime.itch.io/pixel-it-gameboy-font. The bundled readme states
CC BY-NC-ND 3.0 (https://creativecommons.org/licenses/by-nc-nd/3.0/); the itch
page metadata instead states 4.0. Preserve the original notices and packages.
The font data retain their noncommercial/no-derivatives license and are NOT
covered by the code's MIT OR Apache-2.0 license. They are confined to this
optional demo, excluded from the coco-graphics crate's default font data.
Native-grid conversion preserves all original glyph drawings and descenders;
no accented glyphs or redesigned outlines are added. The distributable demo
ZIP includes all original packages, including their OTF/TTF/WOFF2 and readmes.
