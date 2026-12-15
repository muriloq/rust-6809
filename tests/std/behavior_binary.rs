#[macro_use]mod support;
use std::{fs,io::{Read,Write,Seek,SeekFrom}};
fn main(){
 let seed=support::input();let mut bytes=[0u8;129];
 for (i,b)in bytes.iter_mut().enumerate(){*b=(i as u8).wrapping_mul(17)^seed;}
 let mut f=support::must(fs::File::create("BINARY.BIN"));support::must(f.write_all(&bytes));support::must(f.flush());drop(f);
 let mut f=support::must(fs::File::open("BINARY.BIN"));let mut total=0;
 for size in [1usize,2,15,16,31,64]{let mut buffer=[0u8;64];let n=support::must(f.read(&mut buffer[..size]));assert_eq!(n,size);for(i,&b)in buffer[..n].iter().enumerate(){assert_eq!(b,((total+i)as u8).wrapping_mul(17)^seed);}total+=n;}
 assert_eq!(total,129);assert_eq!(support::must(f.read(&mut[0])),0);
 support::must(f.seek(SeekFrom::Start(127)));let mut tail=[0;2];support::must(f.read_exact(&mut tail));assert_eq!(tail,[127u8.wrapping_mul(17)^seed,128u8.wrapping_mul(17)^seed]);
 assert_eq!(f.read_exact(&mut[0]).err().unwrap().kind(),std::io::ErrorKind::UnexpectedEof);
 support::must(f.read_exact(&mut[]));support::done("behavior_binary");
}
