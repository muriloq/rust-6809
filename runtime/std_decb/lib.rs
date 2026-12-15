//! Disk BASIC platform root for the pinned Rust standard library. Single process.
#![no_std]
#![feature(staged_api,rustc_attrs,lang_items,alloc_error_handler,prelude_import)]
#![feature(rustc_private,alloc_io,core_io_internals,io_error_internals,io_const_error,raw_os_error_ty)]
#![feature(allocator_api,allocator_ext,panic_internals,never_type)]
#![unstable(feature="std_decb",issue="none")]
#![default_lib_allocator]
#![needs_panic_runtime]
#![allow(ineffective_unstable_reexports,internal_features,unused_imports,dead_code,unused_attributes)]
#[macro_use] extern crate alloc as alloc_crate;
extern crate coco_runtime;
extern crate hashbrown;
extern crate libm;
pub mod prelude;
#[prelude_import] use prelude::rust_2024::*;
pub use core::{any,array,async_iter,cell,char,clone,cmp,convert,default,error,future,hint,intrinsics,iter,marker,mem,ops,option,pin,primitive,ptr,result};
pub use core::{i8,i16,i32,i64,i128,isize,u8,u16,u32,u64,u128,usize};
pub use core::{assert,assert_eq,assert_ne,debug_assert,debug_assert_eq,debug_assert_ne,cfg,column,compile_error,concat,env,file,format_args,include,include_bytes,include_str,line,matches,module_path,option_env,stringify,todo,unimplemented,unreachable,write,writeln};
pub use alloc_crate::{borrow,boxed,fmt,format,rc,slice,str,string,vec};
pub mod alloc;
pub mod io;
pub mod fs;
pub mod panic;
pub mod process;
#[cfg(target_os="os9")]#[path="env_os9.rs"]pub mod env;
pub mod rt;
mod sys;
pub mod ffi;
pub mod path;
pub mod ascii;
pub mod byte_str;
pub mod num;
pub mod hash;
pub mod collections;
pub mod os;
#[macro_export] macro_rules! panic {($($arg:tt)*)=>{core::panic!($($arg)*)};}
#[macro_export] macro_rules! print {($($arg:tt)*)=>{{$crate::io::_print(core::format_args!($($arg)*));}};}
#[macro_export] macro_rules! println {()=>{$crate::print!("\n")};($($arg:tt)*)=>{$crate::print!("{}\n",core::format_args!($($arg)*))};}
#[macro_export] macro_rules! eprint {($($arg:tt)*)=>{{$crate::io::_eprint(core::format_args!($($arg)*));}};}
#[macro_export] macro_rules! eprintln {()=>{$crate::eprint!("\n")};($($arg:tt)*)=>{$crate::eprint!("{}\n",core::format_args!($($arg)*))};}
#[macro_export] macro_rules! dbg {
 ()=>{$crate::eprintln!("[{}:{}:{}]",core::file!(),core::line!(),core::column!())};
 ($val:expr $(,)?)=>{match $val {tmp=>{$crate::eprintln!("[{}:{}:{}] {} = {:#?}",core::file!(),core::line!(),core::column!(),core::stringify!($val),&tmp);tmp}}};
 ($($val:expr),+ $(,)?)=>{($($crate::dbg!($val)),+,)};
}
#[cfg(target_os="decb")]
#[link(name="coco_std_decb",kind="static")] unsafe extern "C" {}
#[cfg(target_os="os9")]
#[link(name="coco_std_os9",kind="static")] unsafe extern "C" {}
#[panic_handler] fn report(info:&core::panic::PanicInfo)->! {panic::report(info)}
#[alloc_error_handler] fn oom(layout:core::alloc::Layout)->! {alloc::report_oom(layout)}

#[macro_export] macro_rules! is_x86_feature_detected {($($t:tt)*)=>{compile_error!("x86 feature detection is unavailable on MC6809")};}

#[cfg(target_os="decb")]
#[link(name="decb",kind="static")] unsafe extern "C" {}
#[cfg(target_os="decb")]
#[link(name="c",kind="static")] unsafe extern "C" {}
#[cfg(target_os="os9")]
#[link(name="c",kind="static",modifiers="-bundle")] unsafe extern "C" {}
#[cfg(target_os="os9")]
#[link(name="os9",kind="static",modifiers="-bundle")] unsafe extern "C" {}

#[path="num/f32.rs"]pub mod f32;
#[path="num/f64.rs"]pub mod f64;
#[cfg(target_os="decb")]mod math;
#[cfg(target_os="os9")]#[path="math_os9.rs"]mod math;
#[cfg(target_os="os9")]
#[unsafe(no_mangle)]pub extern "Rust" fn __coco_std_math_panic(info:&core::panic::PanicInfo)->!{panic::report(info)}

pub mod backtrace;
pub mod task{pub use core::task::*;pub use alloc_crate::task::*;}
pub mod arch{pub use core::arch::*;}
pub use core::{concat_bytes,assert_matches};

pub use core::{debug_assert_matches,r#try,derive,cfg_select,const_format_args,format_args_nl,log_syntax,trace_macros};
