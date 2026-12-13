#[macro_use] mod support;
use std::io::{Read,Write,Seek,SeekFrom};
fn open(unit:u8)->std::fs::File{support::must(std::fs::OpenOptions::new().read(true).write(true).create(true).truncate(true).open(support::volume_path(unit)))}
fn main(){
 let key=support::input();let mut left=open(1);let mut right=open(3);
 support::must(left.write_all(&[key,1,254]));support::must(right.write_all(&[key,3,252]));
 support::must(std::fs::write("ROOT.BIN",[key,0,255]));
 let mut clone=support::must(left.try_clone());
 support::must(right.seek(SeekFrom::Start(0)));let mut b=[0;3];support::must(right.read_exact(&mut b));assert_eq!(b,[key,3,252]);
 support::must(clone.seek(SeekFrom::Start(0)));support::must(clone.read_exact(&mut b));assert_eq!(b,[key,1,254]);
 assert_eq!(support::must(left.stream_position()),3);assert_eq!(support::must(right.metadata()).len(),3);
 assert_eq!(support::must(std::fs::read("ROOT.BIN")),[key,0,255]);
 support::drive_limit_probe(key.wrapping_sub(71));
 support::done("hdb_multiple_volumes");
}
