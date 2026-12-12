//! Rust sysroot binding to LLVM-MC6809's real native compiler-rt archive.
//! No arithmetic/memory operations are implemented or stubbed in this crate.
#![no_std]
#![feature(compiler_builtins)]
#![compiler_builtins]
#![no_builtins]

#[link(name = "clang_rt.builtins", kind = "static")]
unsafe extern "C" {}
