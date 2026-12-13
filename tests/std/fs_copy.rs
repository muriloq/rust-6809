#[macro_use]mod support;use std::fs;
fn main(){let k=support::input();support::must(fs::write("SRC.BIN",[k,2]));assert_eq!(support::must(fs::copy("SRC.BIN","DST.BIN")),2);if support::rejects_self_copy(){assert!(fs::copy("SRC.BIN","0:/SRC.BIN").is_err());}assert_eq!(support::must(fs::read("SRC.BIN")),[k,2]);assert_eq!(support::must(fs::read("DST.BIN")),[k,2]);support::done("fs_copy");}
