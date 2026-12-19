use std::{env,fs,path::PathBuf,process::Command};
fn main(){
 let root=PathBuf::from(env::var_os("COCO_PROJECT_ROOT").expect("build with tools/build_tiny_adventure.py"));
 let out=PathBuf::from(env::var_os("OUT_DIR").unwrap());
 fs::write(out.join("entry.S"),".section .text.tiny_game_stack,\"ax\",@progbits\n.globl tiny_game_stack\ntiny_game_stack:\n sts $37f0\n lds #$37e0\n jsr tiny_game_run\n lds $37f0\n rts\n").unwrap();
 assert!(Command::new(root.join("tools/mc6809-decb-clang")).args(["-mcpu=mc6809","-c"]).arg(out.join("entry.S")).arg("-o").arg(out.join("entry.o")).status().unwrap().success());
 assert!(Command::new(root.join(".sources/mc6809/bin/llvm-ar")).arg("rcs").arg(out.join("libtiny_entry.a")).arg(out.join("entry.o")).status().unwrap().success());
 println!("cargo:rustc-link-search=native={}",out.display());println!("cargo:rustc-link-lib=static=tiny_entry");println!("cargo:rerun-if-changed=build.rs");
}
