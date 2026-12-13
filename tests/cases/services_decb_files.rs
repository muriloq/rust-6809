use coco_runtime::{fs::{File,read_dir,remove_file},io::{Read,Write}};
pub fn run(a:u16,b:u16,_:u16)->u32 {
 #[cfg(not(target_os="decb"))] {let _=(a,b);return 1;}
 #[cfg(target_os="decb")]
 {
 let mut block=[0;257];for i in 0..257 {block[i]=(a as u8).wrapping_add((i as u8).wrapping_mul(b as u8));}
 let Ok(mut file)=File::create("RUST.DAT") else{return 2;};
 for _ in 0..10 {if file.write_all(&block).is_err(){return 3;}}
 if file.close().is_err(){return 4;}
 let Ok(mut file)=File::open("rust.dat") else{return 5;};
 for _ in 0..10 {let mut check=[0;257];if file.read_exact(&mut check).is_err(){return 6;}for i in 0..257 {if check[i]!=block[i]{return 7;}}}
 if file.read(&mut block[..1])!=Ok(0)||file.close().is_err(){return 8;}
 let Ok(dir)=read_dir(".") else{return 9;};let mut found=false;
 for entry in dir {let Ok(e)=entry else{return 10;};if e.file_name()=="RUST.DAT"{found=true;}}
 if !found{return 11;}
 // Preserve RUST.DAT for the independent host disk oracle after BASIC returns.
 let Ok(mut file)=File::create("TEMP.DAT") else{return 12;};if file.write_all(&[42]).is_err()||file.close().is_err(){return 13;}
 if remove_file("TEMP.DAT").is_err(){return 14;}
 1
 }
}
