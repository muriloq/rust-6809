# Changelog

## 0.1.0-alpha.1

First rust-coco alpha candidate for Linux x86-64 / WSL2 hosts.

- Patched Rust/LLVM 6809 compiler with pinned core/alloc and a bounded std port.
- Separate runtime, graphics, video and console libraries; optional fonts and
  embedded-graphics integration.
- VDG, SG and PMODE backends with explicit native layouts and color conflicts.
- PMODE 4 at 32/40/42/51 columns, editable pt-BR bitmap fonts, bold and underline.
- Practical ANSI subset, raw/blocking/nonblocking input and manual panning.
- HDB-DOS all-RAM launch profile preserving firmware workspace.
- Explicit whole-buffer swap and caller-budgeted paged storage.
- OS-9 Level 1/2 support with driver-specific presentation requirements.
- Fixed OS-9 graphics allocation order and masked write-error handling.
- Consistent libc errno conversion for shared OS-9 directory services.
- Resumable qualification with verified stage and OS-9 execution checkpoints.
- Reproducible qualification, clean-commit source/SDK packaging and SDK
  relocation/build/execution verification.

Alpha limitations: public APIs can change; partial std; no threads, networking
or unwinding; all-RAM IRQ/FIRQ hooks unavailable. Physical hardware qualification
is pending. Only explicitly executed configurations count as verified. Runtime
ROM images and OS disks are not distributed. The pinned native runtime is an
external dependency and retains its upstream notices.
