#[macro_use]mod support;
#[inline(never)]
fn descend(depth:u8,k:u8)->u16{
 let mut local=[0u8;257];
 for i in 0..257{local[i]=k.wrapping_add(i as u8);}
 support::opaque_stack(local.as_mut_ptr());
 let rest=if depth==0{0}else{descend(depth-1,k.wrapping_add(3))};
 for i in 0..257{assert_eq!(local[i],k.wrapping_add(i as u8));}
 rest.wrapping_add(local[0]as u16).wrapping_add(local[128]as u16).wrapping_add(local[256]as u16)
}
fn main(){
 let k=support::input();assert_eq!(k,75);assert_eq!(descend(3,k),1466);
 let mut a=Vec::with_capacity(17);a.resize(17,k);
 let mut b=Box::new(0x1234abcdu32);
 support::opaque_stack(a.as_mut_ptr());
 support::opaque_stack((&mut *b as *mut u32).cast());
 assert_eq!(a.as_slice(),&[75u8;17]);assert_eq!(*b,0x1234abcdu32);
 drop(b);drop(a);support::done("resource_witness");
}
