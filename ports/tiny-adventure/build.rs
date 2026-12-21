use std::{env,fs,path::PathBuf,process::Command};
fn main(){
 let root=PathBuf::from(env::var_os("COCO_PROJECT_ROOT").expect("build with tools/build_tiny_adventure.py"));
 let out=PathBuf::from(env::var_os("OUT_DIR").unwrap());
 let game_stack = 0x37f0;
 let return_instruction = "rts";
 fs::write(out.join("entry.S"),format!(".section .text.tiny_game_stack,\"ax\",@progbits\n.globl tiny_game_stack,tiny_game_returned,tiny_game_restored\n.extern std_banked_resume\ntiny_game_stack:\n sts tiny_game_saved_s\n lds #${game_stack:04x}\n jsr tiny_game_run\ntiny_game_returned:\n lds tiny_game_saved_s\ntiny_game_restored:\n {return_instruction}\n.section .bss.tiny_stack,\"aw\",@nobits\n.globl tiny_game_saved_s\ntiny_game_saved_s: .space 2\n")).unwrap();
 assert!(Command::new(root.join("tools/mc6809-decb-clang")).args(["-mcpu=mc6809","-c"]).arg(out.join("entry.S")).arg("-o").arg(out.join("entry.o")).status().unwrap().success());
 assert!(Command::new(root.join(".sources/mc6809/bin/llvm-ar")).arg("rcs").arg(out.join("libtiny_entry.a")).arg(out.join("entry.o")).status().unwrap().success());
 let driver = "src/wobble_console.S";
 let mut asm=Command::new(root.join("tools/mc6809-decb-clang"));
 asm.args(["-mcpu=mc6809", "-c", "-DTINY_OPENING_VOICE", "-DTINY_ADVENTURE_MUSIC"]);
 if std::path::Path::new("src/scanline_phrase.inc").is_file() {
  asm.args(["-DTINY_SCANLINE_TONE", "-DTINY_SCANLINE_MUSIC"]);
 } else if std::path::Path::new("src/scanline_tone.inc").is_file() {
  asm.arg("-DTINY_SCANLINE_TONE");
 } else {
  asm.arg("-DTINY_EBDT_FULL");
  println!("cargo:rerun-if-changed=src/music_score.inc");
 }
 for input in ["music_ebdt.inc", "music_full.inc", "pmode4_40.inc"] {
  println!("cargo:rerun-if-changed=src/{input}");
 }
 println!("cargo:rerun-if-changed=src/wobble_scanline_probe.inc");
 println!("cargo:rerun-if-changed=src/scanline_tone.inc");
 println!("cargo:rerun-if-changed=src/scanline_phrase.inc");
 assert!(asm.arg(&driver).arg("-o").arg(out.join("display.o")).status().unwrap().success());
 assert!(Command::new(root.join(".sources/mc6809/bin/llvm-ar")).arg("r").arg(out.join("libtiny_entry.a")).arg(out.join("display.o")).status().unwrap().success());
 println!("cargo:rerun-if-changed={driver}");
 println!("cargo:rustc-link-search=native={}",out.display());println!("cargo:rustc-link-lib=static=tiny_entry");println!("cargo:rerun-if-changed=build.rs");
}
