use std::{env,fs,path::PathBuf,process::Command};
use coco_graphics::font::*;
fn has(name:&str)->bool{env::var_os(format!("CARGO_FEATURE_{name}")).is_some()}
fn main(){
 println!("cargo:rerun-if-changed=build.rs");
 let out=PathBuf::from(env::var_os("OUT_DIR").unwrap());
 if has("MENU")&&env::var("CARGO_CFG_TARGET_ARCH").unwrap_or_default()=="mc6809"&&env::var("CARGO_CFG_TARGET_OS").unwrap_or_default()=="decb"{
  let root=PathBuf::from(env::var_os("CARGO_MANIFEST_DIR").unwrap()).parent().unwrap().parent().unwrap().to_path_buf();
  let asm=".section .text.coco_main,\"ax\",@progbits\n.globl coco_main\ncoco_main:\n sts $37f8\n lds #$37e0\n jsr coco_viewer_main\n lds $37f8\n rts\n";
  let mut asm=asm.to_string();
  for name in ["begin","end","ready"]{asm.push_str(&format!(".section .text.coco_viewer_{name},\"ax\",@progbits\n.globl coco_viewer_{name}\ncoco_viewer_{name}:\n rts\n"));}
  fs::write(out.join("entry.S"),asm).unwrap();
  assert!(Command::new(root.join("tools/mc6809-decb-clang")).args(["-mcpu=mc6809","-c"]).arg(out.join("entry.S")).arg("-o").arg(out.join("entry.o")).status().unwrap().success());
  assert!(Command::new(root.join(".sources/mc6809/bin/llvm-ar")).arg("rcs").arg(out.join("libconsole_entry.a")).arg(out.join("entry.o")).status().unwrap().success());
  println!("cargo:rustc-link-search=native={}",out.display());println!("cargo:rustc-link-lib=static=console_entry");
 }
 if !has("BITMAP"){return;}
 assert_eq!(["PMODE2","PMODE3","PMODE4","SG8","SG12","SG24"].iter().filter(|name|has(name)).count(),1,"select exactly one bitmap mode");
 assert!(["COLUMNS40","COLUMNS42","COLUMNS51"].iter().filter(|name|has(name)).count()<=1,"select one PMODE 4 column layout");


 let small=has("COLUMNS51")||(!has("PMODE4")&&!has("LARGEFONT"));
 let (source,width,height)=if small{(&FONT_3X8[..],3,8)}else{(&FONT_5X7[..],5,7)};
 let pitch=if has("PMODE4")&&!has("COLUMNS40")&&!has("COLUMNS42")&&!has("COLUMNS51"){8}else if small{4}else{6};
 let columns=if has("PMODE4"){if has("COLUMNS51"){51}else if has("COLUMNS40"){40}else if has("COLUMNS42"){42}else{32}}else if has("SG8"){if small{6}else{3}}else if has("SG12")||has("SG24"){if small{16}else{10}}else{if small{32}else{21}};
 let compact_bank=|source:&[u8],height:usize|->Vec<u8>{(0..96).chain(160..224).flat_map(|glyph|source[glyph*height..glyph*height+height].iter().copied()).collect()};
 let compact=compact_bank(source,height);
 if has("MENU"){for(p,source,h)in[(4,&FONT_3X8[..],8),(6,&FONT_5X7[..],7),(8,&FONT_5X7[..],7)]{fs::write(out.join(format!("font-{p}.bin")),compact_bank(source,h)).unwrap();}}
 fs::write(out.join("font.rs"),format!("pub static BITMAP:[u8;{}]={compact:?};\npub const WIDTH:u8={width};pub const HEIGHT:u8={height};pub const PITCH:u8={pitch};pub const COLUMNS:u16={columns};\n",compact.len())).unwrap();
}
