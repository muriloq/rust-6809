use coco_runtime::{fs::{self,File},io::{Read,Write}};
pub fn run(a:u16,b:u16,_:u16)->u32{
 #[cfg(not(target_os="decb"))]{let _=(a,b);return 1;}
 #[cfg(target_os="decb")]{
 let data=[a as u8,b as u8];let Ok(mut file)=File::create("COLLIDE.BIN")else{return 2;};if file.write_all(&data).is_err()||file.close().is_err(){return 3;}
 let Ok(live)=File::open("COLLIDE.BIN")else{return 4;};
 let Ok(mut collision)=live.try_clone()else{return 5;};
 // Inherited shared descriptors occupy 0..2. The file is descriptor 3;
 // its clone and the next legacy directory handle are both number 4.
 if live.as_raw_fd()!=3||collision.as_raw_fd()!=4{return 6;}
 let Ok(directory)=fs::read_dir("/")else{return 6;};drop(directory);
 let mut out=[0;2];if collision.read_exact(&mut out).is_err()||out!=data{return 7;}
 drop(collision);drop(live);
 if fs::remove_file("COLLIDE.BIN").is_err(){return 8;}1
 }
}
