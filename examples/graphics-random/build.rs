use std::{env,fs,path::PathBuf};
fn main(){
 let modes=["pmode0","pmode1","pmode2","pmode3","pmode4","sg4","sg8","sg12","sg24"];
 let chosen:Vec<_>=modes.iter().enumerate().filter(|(_,m)|env::var_os(format!("CARGO_FEATURE_{}",m.to_uppercase())).is_some()).collect();
 assert_eq!(chosen.len(),1,"select exactly one graphics mode");
 let (index,name)=chosen[0];let mut ty=name.to_string();ty[..1].make_ascii_uppercase();
 fs::write(PathBuf::from(env::var_os("OUT_DIR").unwrap()).join("mode.rs"),format!("type Active=coco_graphics::{ty}; const MODE_INDEX:u8={index};")).unwrap();
 println!("cargo:rerun-if-changed=build.rs");
}
