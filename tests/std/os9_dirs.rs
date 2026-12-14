#[macro_use]mod support;
use std::fs;
fn main(){
 let k=support::input();support::must(fs::create_dir_all("TREE/INNER"));support::must(fs::create_dir_all("TREE/INNER"));
 support::must(fs::write("TREE/INNER/DATA",[k,0,255]));
 assert!(support::must(fs::metadata("TREE/INNER")).is_dir());
 let mut entries=support::must(fs::read_dir("TREE/INNER"));let entry=support::must(entries.next().unwrap());
 assert_eq!(entry.file_name(),"DATA");assert!(support::must(entry.file_type()).is_file());assert!(entries.next().is_none());drop(entries);
 assert_eq!(support::must(fs::read(entry.path())),[k,0,255]);drop(entry);
 let canonical=support::must(fs::canonicalize("TREE/../TREE/INNER/DATA"));assert!(canonical.is_absolute());
 assert_eq!(support::must(fs::read(&canonical)),[k,0,255]);
 support::must(fs::remove_dir_all("TREE"));assert!(!support::must(fs::exists("TREE")));
 assert_eq!(fs::read_dir("ABSENT").err().unwrap().kind(),std::io::ErrorKind::NotFound);
 support::done("os9_dirs");
}
