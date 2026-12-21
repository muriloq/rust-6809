use std::{env,fs,path::PathBuf,process::Command};
fn main(){
 let root=PathBuf::from(env::var_os("COCO_PROJECT_ROOT").expect("build with tools/build_tiny_adventure.py"));
 let out=PathBuf::from(env::var_os("OUT_DIR").unwrap());
 let wobble_console=env::var_os("CARGO_FEATURE_WOBBLE_CONSOLE").is_some();
 let game_stack=if wobble_console{0x37f0}else{0x7fe0};
 // Rust main can live above the ROM boundary. Return to the CRT
 // with RAM mapped so that the CRT can finish before enabling ROM.
 let return_instruction=if wobble_console||env::var_os("CARGO_FEATURE_WOBBLE_VIEWER").is_some(){"rts"}else{"jmp std_banked_resume"};
 fs::write(out.join("entry.S"),format!(".section .text.tiny_game_stack,\"ax\",@progbits\n.globl tiny_game_stack,tiny_game_returned,tiny_game_restored\n.extern std_banked_resume\ntiny_game_stack:\n sts tiny_game_saved_s\n lds #${game_stack:04x}\n jsr tiny_game_run\ntiny_game_returned:\n lds tiny_game_saved_s\ntiny_game_restored:\n {return_instruction}\n.section .bss.tiny_stack,\"aw\",@nobits\n.globl tiny_game_saved_s\ntiny_game_saved_s: .space 2\n")).unwrap();
 assert!(Command::new(root.join("tools/mc6809-decb-clang")).args(["-mcpu=mc6809","-c"]).arg(out.join("entry.S")).arg("-o").arg(out.join("entry.o")).status().unwrap().success());
 assert!(Command::new(root.join(".sources/mc6809/bin/llvm-ar")).arg("rcs").arg(out.join("libtiny_entry.a")).arg(out.join("entry.o")).status().unwrap().success());
 let display=if env::var_os("CARGO_FEATURE_WOBBLE_CONSOLE").is_some(){"wobble_console"}else if env::var_os("CARGO_FEATURE_WOBBLE_VIEWER").is_some(){"wobble_viewer"}else if env::var_os("CARGO_FEATURE_WOBBLE").is_some(){"wobble"}else{"raster"};
 let driver=format!("src/{display}.S");
 let mut asm=Command::new(root.join("tools/mc6809-decb-clang"));
 asm.args(["-mcpu=mc6809","-c"]);
 if env::var_os("CARGO_FEATURE_OPENING_VOICE").is_some(){
  asm.arg("-DTINY_OPENING_VOICE");
 }
 if env::var_os("CARGO_FEATURE_MUSIC").is_some(){
  asm.arg("-DTINY_ADVENTURE_MUSIC");
  println!("cargo:rerun-if-changed=src/music_ebdt.inc");
  println!("cargo:rerun-if-changed=src/music_score.inc");
  if env::var_os("CARGO_FEATURE_MUSIC_FULL").is_some(){
   asm.arg("-DTINY_EBDT_FULL");
   if env::var_os("CARGO_FEATURE_MUSIC_FAST").is_some(){
    asm.arg("-DTINY_EBDT_FAST");
   }
   println!("cargo:rerun-if-changed=src/music_full.inc");
  }
 }
 assert!(asm.arg(&driver).arg("-o").arg(out.join("display.o")).status().unwrap().success());
 assert!(Command::new(root.join(".sources/mc6809/bin/llvm-ar")).arg("r").arg(out.join("libtiny_entry.a")).arg(out.join("display.o")).status().unwrap().success());
 if env::var_os("CARGO_FEATURE_DEFLATE").is_some(){
 assert!(Command::new(root.join("tools/mc6809-decb-clang")).args(["-mcpu=mc6809","-Oz","-ffunction-sections","-fdata-sections","-c","src/inflate.c","-o"]).arg(out.join("inflate.o")).status().unwrap().success());
 assert!(Command::new(root.join(".sources/mc6809/bin/llvm-ar")).arg("r").arg(out.join("libtiny_entry.a")).arg(out.join("inflate.o")).status().unwrap().success());
 assert!(Command::new(root.join("tools/mc6809-decb-clang")).args(["-mcpu=mc6809","-c","src/inflate.S","-o"]).arg(out.join("inflate_fast.o")).status().unwrap().success());
 assert!(Command::new(root.join(".sources/mc6809/bin/llvm-ar")).arg("r").arg(out.join("libtiny_entry.a")).arg(out.join("inflate_fast.o")).status().unwrap().success());
 println!("cargo:rerun-if-changed=src/inflate.S");
 println!("cargo:rerun-if-changed=src/inflate.c");
 }else{
  assert!(Command::new(root.join("tools/mc6809-decb-clang")).args(["-mcpu=mc6809","-c","src/rle.S","-o"]).arg(out.join("rle.o")).status().unwrap().success());
  assert!(Command::new(root.join(".sources/mc6809/bin/llvm-ar")).arg("r").arg(out.join("libtiny_entry.a")).arg(out.join("rle.o")).status().unwrap().success());
 }
 println!("cargo:rerun-if-changed=src/rle.S");
 println!("cargo:rerun-if-changed={driver}");
 println!("cargo:rustc-link-search=native={}",out.display());println!("cargo:rustc-link-lib=static=tiny_entry");println!("cargo:rerun-if-changed=build.rs");
}
