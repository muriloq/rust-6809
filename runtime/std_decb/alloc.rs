pub use alloc_crate::alloc::*;
static HEAP:coco_runtime::arena::GlobalArena<HEAP_BYTES,HEAP_SLOTS>=unsafe{coco_runtime::arena::GlobalArena::new()};
include!("heap_config.rs");
#[derive(Clone,Copy,Debug,Default)] pub struct System;
unsafe impl GlobalAlloc for System {
 unsafe fn alloc(&self,l:Layout)->*mut u8{unsafe{HEAP.alloc(l)}}
 unsafe fn dealloc(&self,p:*mut u8,l:Layout){unsafe{HEAP.dealloc(p,l)}}
 unsafe fn realloc(&self,p:*mut u8,l:Layout,n:usize)->*mut u8{unsafe{HEAP.realloc(p,l,n)}}
 unsafe fn alloc_zeroed(&self,l:Layout)->*mut u8{unsafe{HEAP.alloc_zeroed(l)}}
}
pub mod __default_lib_allocator {
 use super::*;
 #[rustc_std_internal_symbol] pub unsafe extern "C" fn __rdl_alloc(n:usize,a:usize)->*mut u8{unsafe{System.alloc(Layout::from_size_align_unchecked(n,a))}}
 #[rustc_std_internal_symbol] pub unsafe extern "C" fn __rdl_dealloc(p:*mut u8,n:usize,a:usize){unsafe{System.dealloc(p,Layout::from_size_align_unchecked(n,a))}}
 #[rustc_std_internal_symbol] pub unsafe extern "C" fn __rdl_realloc(p:*mut u8,n:usize,a:usize,m:usize)->*mut u8{unsafe{System.realloc(p,Layout::from_size_align_unchecked(n,a),m)}}
 #[rustc_std_internal_symbol] pub unsafe extern "C" fn __rdl_alloc_zeroed(n:usize,a:usize)->*mut u8{unsafe{System.alloc_zeroed(Layout::from_size_align_unchecked(n,a))}}
}
struct Hook(core::cell::UnsafeCell<Option<fn(Layout)>>);unsafe impl Sync for Hook{}
static HOOK:Hook=Hook(core::cell::UnsafeCell::new(None));
fn default_hook(l:Layout){use crate::io::Write;let _=crate::io::stderr().write_fmt(format_args!("allocation failed: {} bytes, alignment {}\n",l.size(),l.align()));}
#[unstable(feature="alloc_error_hook",issue="51245")]
pub fn set_alloc_error_hook(h:fn(Layout)){unsafe{*HOOK.0.get()=Some(h);}}
#[unstable(feature="alloc_error_hook",issue="51245")]
pub fn take_alloc_error_hook()->fn(Layout){unsafe{(*HOOK.0.get()).take().unwrap_or(default_hook)}}
pub(crate) fn report_oom(l:Layout)->! {use crate::io::Write;unsafe{(*HOOK.0.get()).unwrap_or(default_hook)(l);}coco_runtime::process::exit(102)}

unsafe impl Allocator for System{
 fn allocate(&self,l:Layout)->Result<core::ptr::NonNull<[u8]>,AllocError>{
  let p=if l.size()==0{l.dangling_ptr()}else{core::ptr::NonNull::new(unsafe{GlobalAlloc::alloc(self,l)}).ok_or(AllocError)?};
  Ok(core::ptr::NonNull::slice_from_raw_parts(p,l.size()))
 }
 unsafe fn deallocate(&self,p:core::ptr::NonNull<u8>,l:Layout){if l.size()!=0{unsafe{GlobalAlloc::dealloc(self,p.as_ptr(),l);}}}
}

/// Rust arena metrics: capacity, live block bytes, peak block bytes, successful
/// allocations and failed allocations. Counts saturate at usize::MAX.
pub fn coco_heap_stats()->[usize;5]{unsafe{HEAP.metrics()}}
#[unsafe(no_mangle)]
pub unsafe extern "C" fn __coco_std_heap_stats(out:*mut u16){
 for (i,value) in coco_heap_stats().into_iter().enumerate(){unsafe{out.add(i).write(value as u16);}}
}
#[unsafe(no_mangle)]
pub extern "C" fn __coco_std_heap_reset(){unsafe{HEAP.reset_metrics();}}
