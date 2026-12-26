use std::{env,fs,path::PathBuf,process::Command};
use coco_graphics::font::{udzu_3x3 as micro,another_tiny as tiny,FONT_5X7};
fn run(c:&mut Command){assert!(c.status().unwrap().success());}
fn main(){
 let root=PathBuf::from(env::var_os("CARGO_MANIFEST_DIR").unwrap()).parent().unwrap().parent().unwrap().to_path_buf();
 let out=PathBuf::from(env::var_os("OUT_DIR").unwrap());
 println!("cargo:rerun-if-changed={}",root.join("tools/compile_fonts.py").display());
 println!("cargo:rerun-if-changed=build.rs");
 let native=env::var("CARGO_CFG_TARGET_ARCH").unwrap_or_default()=="mc6809";
 let os=if env::var("CARGO_CFG_TARGET_OS").unwrap_or_default()=="os9"{"os9"}else{"decb"};
 let mut objects=Vec::new();
 for (name,width,height,bytes,text)in [
  ("micro",3,3,&micro::BITMAP[..],"HELLO CRUSTACEOS!"),
  ("tiny",3,8,&tiny::PT_BR_BITMAP[..],"Hello Crustáceos!"),
  ("large",5,7,&FONT_5X7[..],"Hello Crustáceos!")]{
  let dir=out.join(name);fs::create_dir_all(&dir).unwrap();
  let glyphs=(32..32+bytes.len()/height).map(|code|{let mut rows=vec![code];rows.extend(bytes[(code-32)*height..(code-31)*height].iter().map(|&b|b as usize));format!("{rows:?}")}).collect::<Vec<_>>().join(",");
  let input=dir.join("source.json");fs::write(&input,format!("{{\"font\":\"{name}\",\"width\":{width},\"height\":{height},\"glyphs\":[{glyphs}]}}")).unwrap();
  run(Command::new("python3").arg(root.join("tools/compile_fonts.py")).arg("--input").arg(input).args(["--mode","pmode4","--text",text,"--prefix",name,"--x-step","8","--output"]).arg(&dir));
  if native{
   let object=dir.join("font.o");run(Command::new(root.join(format!("tools/mc6809-{os}-clang"))).args(["-mcpu=mc6809","-c"]).arg(dir.join("font.S")).arg("-o").arg(&object));objects.push(object);
  }
 }
 if native{
  run(Command::new(root.join(".sources/mc6809/bin/llvm-ar")).arg("rcs").arg(out.join("libcompiled_fonts.a")).args(objects));
  println!("cargo:rustc-link-search=native={}",out.display());println!("cargo:rustc-link-lib=static=compiled_fonts");
 }
}
