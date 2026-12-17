//! Test-only allocator routing. Each executable calls run synchronously; no
//! thread, IRQ or signal callback allocates during an active test interval.
#![no_std]
#[cfg(not(target_arch="mc6809"))]extern crate std;
use core::{alloc::{GlobalAlloc,Layout},cell::UnsafeCell};
use coco_runtime::arena::GlobalArena;
static HEAP:GlobalArena<512,32>=unsafe{GlobalArena::new()};
struct State{active:bool,fail:bool,injected:u16,drops:u16,pointers:[usize;32]}
struct Shared(UnsafeCell<State>);
unsafe impl Sync for Shared{}
static STATE:Shared=Shared(UnsafeCell::new(State{active:false,fail:false,injected:0,drops:0,pointers:[0;32]}));
struct Allocator;
#[global_allocator]static ALLOCATOR:Allocator=Allocator;
unsafe impl GlobalAlloc for Allocator{
 unsafe fn alloc(&self,layout:Layout)->*mut u8{unsafe{
  let s=&mut *STATE.0.get();
  #[cfg(not(target_arch="mc6809"))]if !s.active{return std::alloc::System.alloc(layout);}
  if s.fail{s.fail=false;s.injected+=1;return core::ptr::null_mut();}
  let p=HEAP.alloc(layout);
  if !p.is_null(){let mut i=0;while i<32&&s.pointers[i]!=0{i+=1;}if i==32{HEAP.dealloc(p,layout);return core::ptr::null_mut();}s.pointers[i]=p as usize;}
  p
 }}
 unsafe fn dealloc(&self,p:*mut u8,layout:Layout){unsafe{
  let s=&mut *STATE.0.get();let mut i=0;while i<32&&s.pointers[i]!=p as usize{i+=1;}
  if i<32{s.pointers[i]=0;HEAP.dealloc(p,layout);return;}
  #[cfg(not(target_arch="mc6809"))]std::alloc::System.dealloc(p,layout);
  #[cfg(target_arch="mc6809")]panic!("untracked test allocation");
 }}
}
pub fn begin()->bool{unsafe{
 let s=&mut *STATE.0.get();if s.active||HEAP.used_bytes()!=0{return false;}
 s.active=true;s.fail=false;s.injected=0;s.drops=0;HEAP.reset_metrics();true
}}
pub fn fail_next(){unsafe{(*STATE.0.get()).fail=true;}}
pub fn failures()->u16{unsafe{(*STATE.0.get()).injected}}
pub fn drops()->u16{unsafe{(*STATE.0.get()).drops}}
pub fn end()->bool{unsafe{let s=&mut *STATE.0.get();s.fail=false;s.active=false;HEAP.used_bytes()==0&&s.pointers.iter().all(|&p|p==0)}}
pub struct Token(pub u16);
impl Drop for Token{fn drop(&mut self){unsafe{(*STATE.0.get()).drops+=1;}}}
#[unsafe(no_mangle)]pub unsafe extern "C" fn alloc_heap_stats(out:*mut u16){unsafe{
 let mut words=HEAP.metrics();words[4]+=(*STATE.0.get()).injected as usize;
 for i in 0..5{out.add(i).write(words[i] as u16);}
}}
#[unsafe(no_mangle)]pub extern "C" fn alloc_heap_reset(){unsafe{HEAP.reset_metrics();}}
pub fn stats()->[usize;5]{unsafe{HEAP.metrics()}}
