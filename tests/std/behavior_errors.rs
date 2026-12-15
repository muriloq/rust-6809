#[macro_use]mod support;
use std::{fs,io::{Read,Write}};
fn main(){
 let seed=support::input();assert_eq!(fs::File::open("MISSING.X").err().unwrap().kind(),std::io::ErrorKind::NotFound);
 assert_eq!(fs::File::create("BAD\0.X").err().unwrap().kind(),std::io::ErrorKind::InvalidInput);
 let mut f=support::must(fs::File::create("RECOVER.BIN"));support::must(f.write_all(&[seed,13,255]));support::must(f.flush());drop(f);
 let mut f=support::must(fs::File::open("RECOVER.BIN"));let mut out=[0;3];support::must(f.read_exact(&mut out));assert_eq!(out,[seed,13,255]);assert_eq!(support::must(f.read(&mut[])),0);assert_eq!(support::must(f.read(&mut[0])),0);
 support::done("behavior_errors");
}
