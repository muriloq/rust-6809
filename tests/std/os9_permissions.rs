#[macro_use]mod support;
mod std_os9_services;
use std::fs;
fn main(){
 let seed=support::input();support::must(fs::write("PERM.BIN",[seed,13,255]));
 let initial=std_os9_services::attributes("PERM.BIN");assert!(initial<256);
 let f=support::must(fs::File::open("PERM.BIN"));let mut p=support::must(f.metadata()).permissions();p.set_readonly(true);support::must(f.set_permissions(p));
 assert!(support::must(fs::metadata("PERM.BIN")).permissions().readonly());assert_eq!(std_os9_services::attributes("PERM.BIN"),initial&!0x12);
 let mut p=support::must(f.metadata()).permissions();p.set_readonly(false);support::must(fs::set_permissions("PERM.BIN",p));drop(f);
 assert!(!support::must(fs::metadata("PERM.BIN")).permissions().readonly());assert_eq!(std_os9_services::attributes("PERM.BIN"),initial|0x12);
 support::must(fs::create_dir("PERMDIR"));let initial=std_os9_services::attributes("PERMDIR");let mut p=support::must(fs::metadata("PERMDIR")).permissions();p.set_readonly(true);support::must(fs::set_permissions("PERMDIR",p));assert_eq!(std_os9_services::attributes("PERMDIR"),initial&!0x12);assert!(support::must(fs::metadata("PERMDIR")).is_dir());
 let mut p=support::must(fs::metadata("PERMDIR")).permissions();p.set_readonly(false);support::must(fs::set_permissions("PERMDIR",p));
 assert_eq!(support::must(fs::read("PERM.BIN")),[seed,13,255]);support::done("os9_permissions");
}
