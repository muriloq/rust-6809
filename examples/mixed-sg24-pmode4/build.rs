use std::{env,path::PathBuf,process::Command};
fn main(){
 println!("cargo:rerun-if-changed=src/raster.S");
 let root=PathBuf::from(env::var_os("CARGO_MANIFEST_DIR").unwrap()).parent().unwrap().parent().unwrap().to_path_buf();
 let out=PathBuf::from(env::var_os("OUT_DIR").unwrap());
 assert!(Command::new(root.join("tools/mc6809-decb-clang")).args(["-mcpu=mc6809","-c","src/raster.S","-o"]).arg(out.join("raster.o")).status().unwrap().success());
 assert!(Command::new(root.join(".sources/mc6809/bin/llvm-ar")).arg("rcs").arg(out.join("libmixed_raster.a")).arg(out.join("raster.o")).status().unwrap().success());
 println!("cargo:rustc-link-search=native={}",out.display());println!("cargo:rustc-link-lib=static=mixed_raster");
}
