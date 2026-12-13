//! Native compiler-rt/SoftFloat archives and portable 128-bit integer helpers.
//! All arithmetic implementations compute their results; no stubs are provided.
#![no_std]
#![feature(compiler_builtins)]
#![compiler_builtins]
#![no_builtins]

#[path = "../crates/coco-runtime/src/wide.rs"]
mod wide;
mod int128;

#[link(name = "clang_rt.builtins", kind = "static")]
unsafe extern "C" {}

#[link(name = "coco_f128", kind = "static")]
unsafe extern "C" {}
