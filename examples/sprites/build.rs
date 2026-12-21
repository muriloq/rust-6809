use std::{env,fs,path::PathBuf};
fn main(){
 let modes=["pmode3","pmode4","sg24"];
 let selected:Vec<_>=modes.iter().enumerate().filter(|(_,m)|env::var_os(format!("CARGO_FEATURE_{}",m.to_uppercase())).is_some()).collect();assert_eq!(selected.len(),1);
 let(index,mode)=selected[0];let mut ty=mode.to_string();ty[..1].make_ascii_uppercase();
 let mut code=format!("type Active=coco_graphics::{ty}; const MODE_INDEX:u8={index}; fn frames()->[Frame<'static,Active>;11]{{[");
 let root=PathBuf::from(env::var_os("CARGO_MANIFEST_DIR").unwrap()).join("generated");
 for(name,n,size)in[("dragon",3,32),("spider",4,16),("wasp",4,16)]{for i in 1..=n{
 let data=root.join(format!("{name}-{i}.{mode}"));println!("cargo:rerun-if-changed={}",data.display());
 code+=&if *mode=="pmode4"{let mask=root.join(format!("{name}-{i}.mask"));format!("Frame::masked({size},{size},include_bytes!({:?}),include_bytes!({:?})).unwrap().with_square_pixels().unwrap(),",data,mask)}else{format!("Frame::new({size},{size},include_bytes!({:?}),<Active as VideoMode>::Color::from_code(0)).unwrap().with_square_pixels().unwrap(),",data)};
 }}code+="]}";fs::write(PathBuf::from(env::var_os("OUT_DIR").unwrap()).join("mode.rs"),code).unwrap();println!("cargo:rerun-if-changed=build.rs");
}
