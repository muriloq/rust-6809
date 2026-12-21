use std::{env,path::PathBuf,process::Command};
fn main(){
    println!(r#"cargo:rustc-check-cfg=cfg(target_arch, values("mc6809"))"#);
    println!("cargo:rerun-if-env-changed=COCO_GRAPHICS_ARCHIVE");
    println!("cargo:rerun-if-env-changed=COCO_GRAPHICS_CC");
    println!("cargo:rerun-if-env-changed=COCO_GRAPHICS_AR");
    println!("cargo:rerun-if-changed=native/kernels.S");
    if env::var("CARGO_CFG_TARGET_ARCH").unwrap_or_default()!="mc6809"{return;}
    if let Some(path)=env::var_os("COCO_GRAPHICS_ARCHIVE"){
        let p=PathBuf::from(path);assert!(p.is_file(),"COCO_GRAPHICS_ARCHIVE does not exist");
        println!("cargo:rerun-if-changed={}",p.display());println!("cargo:rustc-link-search=native={}",p.parent().unwrap().display());return;
    }
    let root=PathBuf::from(env::var_os("CARGO_MANIFEST_DIR").unwrap());
    let repo=root.parent().unwrap().parent().unwrap();let out=PathBuf::from(env::var_os("OUT_DIR").unwrap());
    let platform=if env::var("CARGO_CFG_TARGET_OS").unwrap_or_default()=="os9"{"os9"}else{"decb"};
    let cc=env::var_os("COCO_GRAPHICS_CC").map(PathBuf::from).unwrap_or_else(||repo.join(format!("tools/mc6809-{platform}-clang")));
    let ar=env::var_os("COCO_GRAPHICS_AR").map(PathBuf::from).unwrap_or_else(||repo.join(".sources/mc6809/bin/llvm-ar"));
    let object=out.join("kernels.o");let archive=out.join("libcoco_graphics.a");
    assert!(Command::new(cc).arg("-mcpu=mc6809").arg("-c").arg(root.join("native/kernels.S")).arg("-o").arg(&object).status().expect("set COCO_GRAPHICS_CC to the target compiler").success());
    assert!(Command::new(ar).arg("rcs").arg(&archive).arg(object).status().expect("set COCO_GRAPHICS_AR to llvm-ar").success());
    println!("cargo:rustc-link-search=native={}",out.display());
}
