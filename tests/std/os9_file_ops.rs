#[macro_use]mod support;
use std::{fs::{self,File,OpenOptions},io::{Read,Write,Seek,SeekFrom}};
fn main(){
 let k=support::input();support::must(fs::write("OPS.BIN",[k,0,255,0x55]));
 assert_eq!(support::must(fs::copy("OPS.BIN","COPY.BIN")),4);
 assert_eq!(support::must(fs::read("COPY.BIN")),[k,0,255,0x55]);
 // CoCo rejects self-copy explicitly; the host std API permits it.
 if support::rejects_self_copy(){assert!(fs::copy("OPS.BIN","OPS.BIN").is_err());}
 support::must(fs::rename("COPY.BIN","MOVED.BIN"));assert!(!support::must(fs::exists("COPY.BIN")));
 assert_eq!(support::must(fs::read("MOVED.BIN")),[k,0,255,0x55]);support::must(fs::remove_file("MOVED.BIN"));
 let mut file=support::must(OpenOptions::new().read(true).write(true).open("OPS.BIN"));
 support::must(file.seek(SeekFrom::Start(4)));support::must(file.write_all(&[0xa5;256]));support::must(file.set_len(4));
 support::must(file.seek(SeekFrom::Start(2)));support::must(file.set_len(260));
 assert_eq!(support::must(file.stream_position()),2);assert_eq!(support::must(file.metadata()).len(),260);
 support::must(file.seek(SeekFrom::Start(4)));let mut byte=[0xff];
 for _ in 4..260{support::must(file.read_exact(&mut byte));assert_eq!(byte,[0]);}
 support::must(file.set_len(4));drop(file);
 assert_eq!(support::must(fs::read("OPS.BIN")),[k,0,255,0x55]);
 assert!(!support::must(support::must(File::open("OPS.BIN")).metadata()).permissions().readonly());
 support::done("os9_file_ops");
}
