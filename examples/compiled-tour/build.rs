use std::{env,fs,path::PathBuf,process::Command};
use coco_graphics::font::{another_tiny as tiny,FONT_5X7};
fn run(c:&mut Command){assert!(c.status().unwrap().success());}
fn main(){
 let root=PathBuf::from(env::var_os("CARGO_MANIFEST_DIR").unwrap()).parent().unwrap().parent().unwrap().to_path_buf();
 let out=PathBuf::from(env::var_os("OUT_DIR").unwrap());
 let modes=["pmode0","pmode1","pmode2","pmode3","pmode4","sg4","sg8","sg12","sg24"];
 let selected:Vec<_>=modes.iter().filter(|m|env::var_os(format!("CARGO_FEATURE_{}",m.to_uppercase())).is_some()).collect();assert_eq!(selected.len(),1);let mode=**selected.first().unwrap();
 for script in ["compile_fonts.py","compiled_tour_codegen.py"]{println!("cargo:rerun-if-changed={}",root.join("tools").join(script).display());}
 println!("cargo:rerun-if-changed=build.rs");
 for (name,width,height,bytes)in [("header",3,5,&tiny::UPPER_BITMAP[..]),("tiny",3,if mode.starts_with("sg"){5}else{8},if mode.starts_with("sg"){&tiny::UPPER_BITMAP[..]}else{&tiny::PT_BR_BITMAP[..]}),("large",5,7,&FONT_5X7[..])]{
  let glyphs=(32..32+bytes.len()/height).map(|code|{let mut rows=vec![code];rows.extend(bytes[(code-32)*height..(code-31)*height].iter().map(|&b|b as usize));format!("{rows:?}")}).collect::<Vec<_>>().join(",");
  fs::write(out.join(format!("{name}.json")),format!("{{\"font\":\"{name}\",\"width\":{width},\"height\":{height},\"glyphs\":[{glyphs}]}}")).unwrap();
 }
 let assets=root.join("examples/compiled-tour/fonts/pixel-it/bitmaps.json");println!("cargo:rerun-if-changed={}",assets.display());
 fs::copy(assets,out.join("pixel-it.json")).unwrap();
 let mut generator=Command::new("python3");generator.arg(root.join("tools/compiled_tour_codegen.py")).args(["--mode",mode,"--output"]).arg(&out);
 if env::var_os("CARGO_FEATURE_PIXEL").is_some(){generator.arg("--pixel");}run(&mut generator);
 let mut objects=Vec::new();
 for name in fs::read_to_string(out.join("sources.list")).unwrap().lines(){
  let path=out.join(name);let object=path.with_extension("o");run(Command::new(root.join("tools/mc6809-decb-clang")).args(["-mcpu=mc6809","-c"]).arg(path).arg("-o").arg(&object));objects.push(object);
 }
 run(Command::new(root.join(".sources/mc6809/bin/llvm-ar")).arg("rcs").arg(out.join("libfast_fonts.a")).args(objects));
 println!("cargo:rustc-link-search=native={}",out.display());println!("cargo:rustc-link-lib=static=fast_fonts");
}
