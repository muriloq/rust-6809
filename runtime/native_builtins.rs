//! Native compiler-rt/SoftFloat archives and portable 128-bit integer helpers.
//! All arithmetic implementations compute their results; no stubs are provided.
#![no_std]
#![feature(compiler_builtins)]
#![compiler_builtins]
#![no_builtins]

#[path = "../crates/coco-runtime/src/wide.rs"]
mod wide;
mod int128;

// A bundled archive makes CRT weak references appear resolved even when no
// floating operation survives. OS-9 std selects native objects at final link,
// so an integer-only application does not load FPO9 and consume its address space.
#[cfg_attr(coco_selective_builtins,link(name="clang_rt.builtins",kind="static",modifiers="-bundle"))]
#[cfg_attr(not(coco_selective_builtins),link(name="clang_rt.builtins",kind="static"))]
unsafe extern "C" {}

#[link(name = "coco_f128", kind = "static")]
unsafe extern "C" {}
