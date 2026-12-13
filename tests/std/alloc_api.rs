#![feature(allocator_api)]
#[macro_use]mod support;
use std::alloc::{Allocator,GlobalAlloc,Layout,System};
fn main(){let k=support::input();let l=Layout::from_size_align(7,16).unwrap();let p=support::must(System.allocate(l));assert_eq!((p.as_ptr() as *mut u8 as usize)&15,0);unsafe{let b=p.as_ptr() as *mut u8;b.write(k);assert_eq!(b.read(),k);System.deallocate(p.cast(),l);}let z=Layout::from_size_align(0,64).unwrap();let p=support::must(System.allocate(z));assert_eq!((p.as_ptr() as *mut u8 as usize)&63,0);unsafe{System.deallocate(p.cast(),z);}unsafe{let p=GlobalAlloc::alloc_zeroed(&System,l);assert!(!p.is_null());for i in 0..7{assert_eq!(p.add(i).read(),0);}GlobalAlloc::dealloc(&System,p,l);}let b=Box::new_in(k,System);assert_eq!(*b,k);support::done("alloc_api");}
