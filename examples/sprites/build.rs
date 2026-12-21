use std::{env,fs,path::PathBuf,process::Command};
fn main(){
 let modes=["pmode3","pmode4","sg24"];
 let selected:Vec<_>=modes.iter().enumerate().filter(|(_,m)|env::var_os(format!("CARGO_FEATURE_{}",m.to_uppercase())).is_some()).collect();assert_eq!(selected.len(),1);
 let(index,mode)=selected[0];let mut ty=mode.to_string();ty[..1].make_ascii_uppercase();
 let invaders=env::var_os("CARGO_FEATURE_INVADERS").is_some();
 let groups:&[(&str,usize,usize)]=if invaders {
  &[("crab",4,16),("beetle",4,16),("scorpion",4,16),("mantis",4,16),("defender",4,16)]
 } else { &[("dragon",3,32),("spider",4,16),("wasp",4,16)] };
 let count:usize=groups.iter().map(|&(_,n,_)|n).sum();
 let mut code=format!("type Active=coco_graphics::{ty}; const MODE_INDEX:u8={index}; fn frames()->[Frame<'static,Active>;{count}]{{[");
 let transparent=env::var_os("CARGO_FEATURE_TRANSPARENT").is_some();
 let root=PathBuf::from(env::var_os("CARGO_MANIFEST_DIR").unwrap()).join("generated");
 let assets=if invaders {root.join("invaders")} else {root.clone()};
 for &(name,n,size) in groups {for i in 1..=n{
 let data=assets.join(format!("{name}-{i}.{mode}"));println!("cargo:rerun-if-changed={}",data.display());
 code+=&if !transparent{format!("Frame::opaque({size},{size},include_bytes!({:?})).unwrap().with_square_pixels().unwrap(),",data)}else if *mode=="pmode4"{let mask=assets.join(format!("{name}-{i}.mask"));println!("cargo:rerun-if-changed={}",mask.display());format!("Frame::masked({size},{size},include_bytes!({:?}),include_bytes!({:?})).unwrap().with_square_pixels().unwrap(),",data,mask)}else{format!("Frame::new({size},{size},include_bytes!({:?}),<Active as VideoMode>::Color::from_code(0)).unwrap().with_square_pixels().unwrap(),",data)};
 }}code+="]}";
 let output=PathBuf::from(env::var_os("OUT_DIR").unwrap());
 let repo=root.parent().unwrap().parent().unwrap().parent().unwrap();
 let asm=output.join("sprites.S");
 let script="import sys;sys.path.insert(0,'tools');from sprite_experiment_codegen import generate;generate(sys.argv[1],sys.argv[2])";
 assert!(Command::new("python3").current_dir(repo).args(["-c",script,mode]).arg(&asm).status().unwrap().success());
 let object=output.join("sprites.o");let archive=output.join("libsprite_experiments.a");
 assert!(Command::new(repo.join("tools/mc6809-decb-clang")).args(["-mcpu=mc6809","-c"]).arg(asm).arg("-o").arg(&object).status().unwrap().success());
 assert!(Command::new(repo.join(".sources/mc6809/bin/llvm-ar")).arg("rcs").arg(&archive).arg(&object).status().unwrap().success());
 println!("cargo:rustc-link-search=native={}",output.display());println!("cargo:rustc-link-lib=static=sprite_experiments");
 for p in ["../../tools/sprite_experiment_codegen.py","src/opaque.rs"]{println!("cargo:rerun-if-changed={p}");}
 let widths=if *mode=="sg24"{[8,9,16,17]}else if *mode=="pmode3"{[4,5,8,9]}else{[2,3,4,5]};
 let widths=&widths[..if invaders{2}else{4}];
 code+="unsafe extern \"C\" {";
 for w in widths{for kind in ["words","stack"]{code+=&format!("fn sprite_{kind}_{w}(p:*const u8);");}}code+="}";
 code+="unsafe extern \"C\" {";let phases=if *mode=="sg24"{2}else if *mode=="pmode3"{4}else{8};
 for phase in 0..phases{code+=&format!("fn sprite_cache_{phase}(p:*const u8);");}code+="}";
 code+="fn generated_prepare(packet:&[u8],phase:u16){unsafe{match phase{";
 for phase in 0..phases{code+=&format!("{phase}=>sprite_cache_{phase}(packet.as_ptr()),");}code+="_=>unreachable!()}}}";
 code+="fn generated_copy(packet:&[u8],stack:bool){unsafe{match (packet[5],stack){";
 for w in widths{for (kind,flag)in[("words",false),("stack",true)]{code+=&format!("({w},{flag})=>sprite_{kind}_{w}(packet.as_ptr()),");}}code+="_=>unreachable!()}}}";
fs::write(PathBuf::from(env::var_os("OUT_DIR").unwrap()).join("mode.rs"),code).unwrap();println!("cargo:rerun-if-changed=build.rs");
}
