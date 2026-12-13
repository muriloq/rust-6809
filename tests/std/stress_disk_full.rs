#[macro_use] mod support;
use std::io::{Read,Write,Seek,SeekFrom};
fn byte_at(offset:u32,seed:u8)->u8{((offset.wrapping_mul(17))^((offset>>8).wrapping_mul(29))^((offset>>16).wrapping_mul(97))^(seed as u32)) as u8}
fn main(){
 let seed=support::input();
 support::must(std::fs::write("GUARD.BIN",[seed,seed^255,0x55,0xaa]));
 let mut file=support::must(std::fs::OpenOptions::new().read(true).write(true).create(true).truncate(true).open("FULL.BIN"));
 let mut block=[0;512];let mut written=0u32;let mut full=false;
 while written<156672{
  let left=156672-written;let count=if left>512{512}else{left as usize};
  for i in 0..count{block[i]=byte_at(written+i as u32,seed);}
  match file.write(&block[..count]){
   Ok(0)=>panic!("unexpected zero write"),
   Ok(n)=>written+=n as u32,
   Err(error)=>{assert_eq!(error.kind(),std::io::ErrorKind::StorageFull);full=true;break;}
  }
 }
 if support::flat_volume_error().is_some(){assert!(full);assert!(written>65535);}else{assert!(!full);assert_eq!(written,156672);}
 assert_eq!(support::must(file.metadata()).len(),written as u64);
 support::must(file.seek(SeekFrom::Start(0)));let mut position=0u32;
 while position<written{
  let left=written-position;let count=if left>512{512}else{left as usize};
  support::must(file.read_exact(&mut block[..count]));for i in 0..count{assert_eq!(block[i],byte_at(position+i as u32,seed));}position+=count as u32;
 }
 support::must(file.set_len(0));drop(file);
 support::must(std::fs::write("REUSED.BIN",b"reclaimed"));
 assert_eq!(support::must(std::fs::read("GUARD.BIN")),[seed,seed^255,0x55,0xaa]);
 support::done("stress_disk_full");
}
