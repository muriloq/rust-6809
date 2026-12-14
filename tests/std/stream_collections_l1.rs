// Chunked I/O crosses 127/128 and 255/256 without a full-size allocation.
#[macro_use] mod support;
use std::{io::{Read,Write},fs::File,rc::Rc,cell::RefCell};
fn must<T>(r:std::io::Result<T>)->T{match r{Ok(v)=>v,Err(_)=>panic!("I/O")}}
#[inline(never)]fn byte(i:usize,k:u8)->u8{(i as u8).wrapping_mul(17).wrapping_add(k)^((i>>8) as u8)}
fn main(){
 let k=support::input();let len=if k==48{129}else{257};
 let shared=Rc::new(RefCell::new(Vec::<u16>::with_capacity(4)));
 {let mut v=shared.borrow_mut();for i in 0..4{v.push((k as u16).wrapping_mul(257).wrapping_add(i));}}
 let alias=Rc::clone(&shared);let third=Rc::clone(&alias);
 let mut name=String::with_capacity(16);name.push_str("STREAM");name.push_str(".BIN");
 assert_eq!(Rc::strong_count(&alias),3);
 let mut f=must(File::create(&name));let mut block=[0u8;16];let mut pos=0;
 while pos<len{let n=core::cmp::min(16,len-pos);for j in 0..n{block[j]=byte(pos+j,k);}must(f.write_all(&block[..n]));pos+=n;}
 drop(f);let mut f=must(File::open(&name));pos=0;
 loop{let n=must(f.read(&mut block));if n==0{break;}for j in 0..n{assert_eq!(block[j],byte(pos+j,k));}pos+=n;}
 assert_eq!(pos,len);drop(f);
 for i in 0..4{assert_eq!(third.borrow()[i],(k as u16).wrapping_mul(257).wrapping_add(i as u16));}
 drop(shared);drop(alias);assert_eq!(Rc::strong_count(&third),1);drop(third);drop(name);
 must(std::io::stdout().write_all(b"PASS:stream_collections_l1\n"));
}
