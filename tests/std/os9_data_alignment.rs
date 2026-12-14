#[macro_use]mod support;
use std::{hint::black_box,ptr::{addr_of_mut,read_volatile,write_volatile}};
#[repr(C,align(64))]struct Block([u8;64]);
static mut ZERO:Block=Block([0;64]);
static mut DATA:Block=Block([0xa5;64]);
fn main(){
 let k=support::input();
 for (pointer,initial) in [(addr_of_mut!(ZERO).cast::<u8>(),0),(addr_of_mut!(DATA).cast::<u8>(),0xa5)]{
  assert_eq!(black_box(pointer as usize)&63,0);
  for i in 0..64{assert_eq!(unsafe{read_volatile(pointer.add(i))},initial);unsafe{write_volatile(pointer.add(i),k^(i as u8));}}
  for i in 0..64{assert_eq!(unsafe{read_volatile(pointer.add(i))},k^(i as u8));}
 }
 support::done("os9_data_alignment");
}
