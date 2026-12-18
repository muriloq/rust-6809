use coco_runtime::{fs::{self,File},io::{Read,Write,Error}};
pub fn run(a:u16,b:u16,_:u16)->u32{
 #[cfg(not(any(target_os="os9",target_os="decb")))]{let _=(a,b);return matches!(File::open("OWN.BIN"),Err(Error::Unsupported))as u32;}
 #[cfg(any(target_os="os9",target_os="decb"))]{
 let data=[a as u8,b as u8];let Ok(mut file)=File::create("OWN.BIN")else{return 2;};if file.write_all(&data).is_err()||file.close().is_err(){return 3;}
 let Ok(mut live)=File::open("OWN.BIN")else{return 4;};
 // Directory handles belong to a separate table on DECB. Closing one must
 // never close a shared File descriptor with the same numeric ID.
 let root=if cfg!(target_os="decb"){"/"}else{"."};
 let Ok(mut directory)=fs::read_dir(root)else{return 5;};if directory.next().is_none(){return 6;}drop(directory);
 let mut out=[0;2];if live.read_exact(&mut out).is_err()||out!=data{return 7;}drop(live);
 if fs::rename("OWN.BIN","MOVED.BIN").is_err()||fs::metadata("MOVED.BIN").map(|m|m.len())!=Ok(2)||fs::remove_file("MOVED.BIN").is_err(){return 8;}
 #[cfg(target_os="os9")]
 {
  // Shared OS-9 filesystem services must use the same errno convention.
  let Some(Error::Os(missing))=File::open("MOVED.BIN").err()else{return 9;};
  if fs::read_dir("MOVED.BIN").err()!=Some(Error::Os(missing)){return 10;}
 }
 1
 }
}
