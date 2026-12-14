#[macro_use]mod support;
use std::{fs::{self,File,OpenOptions},io::{Read,Write,Seek,SeekFrom,ErrorKind}};
fn main(){
 let k=support::input();let mut file=support::must(File::create_new("NATIVE.BIN"));
 for n in 0..257u16{support::must(file.write_all(&[(n as u8)^k]));}
 assert_eq!(support::must(file.metadata()).len(),257);
 drop(file);
 let mut file=support::must(OpenOptions::new().read(true).write(true).open("NATIVE.BIN"));
 support::must(file.seek(SeekFrom::Start(127)));
 let mut shared=support::must(file.try_clone());let mut byte=[0];support::must(shared.read_exact(&mut byte));assert_eq!(byte,[127^k]);
 assert_eq!(support::must(file.stream_position()),128);
 let mut separate=support::must(File::open("NATIVE.BIN"));support::must(separate.read_exact(&mut byte));assert_eq!(byte,[k]);drop(separate);drop(shared);
 support::must(file.set_len(3));support::must(file.seek(SeekFrom::Start(0)));
 let mut out=[0;3];support::must(file.read_exact(&mut out));assert_eq!(out,[k,1^k,2^k]);
 #[cfg(target_os="os9")]assert_eq!(file.sync_all().err().unwrap().kind(),ErrorKind::Unsupported);
 drop(file);
 let mut append=support::must(OpenOptions::new().append(true).open("NATIVE.BIN"));
 support::must(append.seek(SeekFrom::Start(0)));support::must(append.write_all(&[0xff]));drop(append);
 assert_eq!(support::must(fs::read("NATIVE.BIN")),[k,1^k,2^k,0xff]);
 assert_eq!(File::create_new("NATIVE.BIN").err().unwrap().kind(),ErrorKind::AlreadyExists);
 assert_eq!(File::open("MISSING.BIN").err().unwrap().kind(),ErrorKind::NotFound);
 support::done("os9_files");
}
