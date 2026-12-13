use coco_runtime::{fs,io::Error};
#[cfg(target_arch="mc6809")]
#[global_allocator]
static HEAP:coco_runtime::arena::GlobalArena<1024,64>=unsafe{coco_runtime::arena::GlobalArena::new()};
pub fn run(a:u16,b:u16,_:u16)->u32{
 #[cfg(not(any(target_os="decb",target_os="os9")))] {let _=(a,b);return 1;}
 #[cfg(any(target_os="decb",target_os="os9"))]
 {
 let path=if cfg!(target_os="decb"){"RUST.DAT"}else{"/dd/RUST.DAT"};
 let root=if cfg!(target_os="decb"){"."}else{"/dd"};
 let mut data=[0;257];for i in 0..257 {data[i]=(a as u8).wrapping_add((i as u8).wrapping_mul(b as u8));}
 if fs::write(path,&data).is_err(){return 2;}
 let Ok(bytes)=fs::read(path) else{return 3;};if bytes.len()!=257{return 4;}for i in 0..257 {if bytes[i]!=data[i]{return 5;}}drop(bytes);
 if !matches!(fs::read_limited(path,256),Err(Error::TooLarge)){return 6;}
 let Ok(dir)=fs::read_dir(root) else{return 7;};let mut found=false;
 for entry in dir {let Ok(e)=entry else{return 8;};let name=e.file_name();if name=="."||name==".."{return 9;}if name=="RUST.DAT"{found=true;}}
 if !found{return 10;}
 if fs::remove_file(path).is_err(){return 11;}
 1
 }
}
