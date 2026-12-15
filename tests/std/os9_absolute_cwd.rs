#[macro_use]mod support;
use std::{fs,env,path};
fn main(){
 assert_eq!(support::input(),75);let original=support::must(env::current_dir());
 support::must(fs::create_dir("PATHDIR"));support::must(env::set_current_dir("PATHDIR"));
 let here=support::must(env::current_dir());assert_eq!(support::must(path::absolute("TEMP.BIN")),here.join("TEMP.BIN"));
 support::must(env::set_current_dir(&original));support::done("os9_absolute_cwd");
}
