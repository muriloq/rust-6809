#[macro_use] mod support;
use std::alloc::{GlobalAlloc,System,Layout};
// Observe the real allocator, not elidable global-allocation operations.
// Global allocation calls may legally disappear or be assumed infallible.
#[inline(never)] unsafe fn alloc(layout:Layout)->*mut u8{
 std::hint::black_box(unsafe{System.alloc(std::hint::black_box(layout))})
}
#[inline(never)] unsafe fn dealloc(pointer:*mut u8,layout:Layout){
 unsafe{System.dealloc(std::hint::black_box(pointer),layout)}
}
fn main(){
 let seed=support::input();
 let unit=Layout::from_size_align(16,16).unwrap();
 let pair=Layout::from_size_align(32,16).unwrap();
 let whole=Layout::from_size_align(512,16).unwrap();
 let mut live=[std::ptr::null_mut::<u8>();32];
 unsafe{
  for i in 0..32{live[i]=alloc(unit);assert!(!live[i].is_null());for j in 0..16{live[i].add(j).write(seed.wrapping_add(i as u8).wrapping_add(j as u8));}}
  let extra=alloc(unit);
  if support::bounded_heap(){assert!(extra.is_null());}else{assert!(!extra.is_null());dealloc(extra,unit);}
  for i in (1..32).step_by(2){dealloc(live[i],unit);live[i]=std::ptr::null_mut();}
  let fragmented=alloc(pair);
  if support::bounded_heap(){assert!(fragmented.is_null());}else{assert!(!fragmented.is_null());dealloc(fragmented,pair);}
  for i in (0..32).step_by(2){for j in 0..16{assert_eq!(live[i].add(j).read(),seed.wrapping_add(i as u8).wrapping_add(j as u8));}dealloc(live[i],unit);}
  let reclaimed=alloc(whole);assert!(!reclaimed.is_null());
  for i in 0..512{reclaimed.add(i).write(seed.wrapping_add(i as u8));}
  for i in 0..512{assert_eq!(reclaimed.add(i).read(),seed.wrapping_add(i as u8));}
  dealloc(reclaimed,whole);
 }
 support::done("stress_heap");
}
