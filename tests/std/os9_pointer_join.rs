#[macro_use]mod support;
use std::{hint::black_box,ptr::{read_volatile,write_volatile}};
#[repr(C,align(4))]struct Local([u16;16]);
fn main(){
 let k=support::input();let mut local=Local([0;16]);let base=black_box(local.0.as_mut_ptr());let index=(k&15)as usize;
 let other=black_box(base.wrapping_add(index));
 for i in 0..=16usize{
  let p=black_box(base.wrapping_add(i));
  assert_eq!(p<other,i<index);assert_eq!(p<=other,i<=index);
  assert_eq!(p>other,i>index);assert_eq!(p>=other,i>=index);
  assert_eq!(p==other,i==index);assert_eq!(p!=other,i!=index);
  if i<16{unsafe{write_volatile(p,((i as u16)<<8)|k as u16);}}
 }
 for i in 0..16{assert_eq!(unsafe{read_volatile(base.add(i))},((i as u16)<<8)|k as u16);}
 support::done("os9_pointer_join");
}
