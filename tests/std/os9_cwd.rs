#[macro_use]mod support;
use std::{fs,env};
fn main(){
 let seed=support::input();let start=support::must(env::current_dir());assert!(start.is_absolute());
 support::must(fs::create_dir("WORK"));support::must(env::set_current_dir("WORK"));
 assert_eq!(support::must(env::current_dir()).file_name().unwrap(),"WORK");
 support::must(fs::write("TEMP.BIN",[seed,13,255]));assert!(env::set_current_dir("MISSING").is_err());assert_eq!(support::must(env::current_dir()).file_name().unwrap(),"WORK");
 assert!(env::set_current_dir("TEMP.BIN").is_err());assert_eq!(support::must(env::current_dir()).file_name().unwrap(),"WORK");
 support::must(env::set_current_dir(&start));assert_eq!(support::must(env::current_dir()),start);drop(start);
 let data=support::must(fs::read("WORK/TEMP.BIN"));assert_eq!(data,[seed,13,255]);support::must(fs::write("CWD.BIN",data));support::must(fs::remove_file("WORK/TEMP.BIN"));support::done("os9_cwd");
}
