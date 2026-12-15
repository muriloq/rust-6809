#[macro_use]mod support;
use std::{fs,io::Read};
fn main(){
 assert_eq!(support::input(),75);
 let raw=[65,255,66,195,40,13,0];support::must(fs::write("UTF8.BIN",raw));
 let mut f=support::must(fs::File::open("UTF8.BIN"));let mut text=String::from("prefix");
 assert_eq!(f.read_to_string(&mut text).err().unwrap().kind(),std::io::ErrorKind::InvalidData);assert_eq!(text,"prefix");drop(text);drop(f);
 assert_eq!(support::must(fs::read("UTF8.BIN")),raw);
 assert_eq!(fs::read_to_string("UTF8.BIN").err().unwrap().kind(),std::io::ErrorKind::InvalidData);
 support::done("behavior_utf8");
}
