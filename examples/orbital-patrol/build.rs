use std::{env, path::PathBuf, process::Command};

fn main() {
    if env::var_os("CARGO_FEATURE_SCORES_IO").is_some()
        || env::var("CARGO_CFG_TARGET_ARCH").as_deref() != Ok("mc6809")
    {
        return;
    }
    let here = PathBuf::from(env::var_os("CARGO_MANIFEST_DIR").unwrap());
    let repo = here.join("../..");
    let out = PathBuf::from(env::var_os("OUT_DIR").unwrap());
    let source = out.join("patrol_blit.S");
    let object = out.join("patrol_blit.o");
    let audio = out.join("patrol_audio.o");
    let lettering = out.join("patrol_lettering.o");
    let archive = out.join("libpatrol_blit.a");
    assert!(Command::new("python3").current_dir(&repo).args([
        "-c",
        "import sys;sys.path.insert(0,'tools');from sprite_experiment_codegen import generate;generate('pmode3',sys.argv[1],sizes=(8,16,32))",
    ]).arg(&source).status().unwrap().success());
    assert!(Command::new(repo.join("tools/mc6809-decb-clang")).args(["-mcpu=mc6809","-c"])
        .arg(source).arg("-o").arg(&object).status().unwrap().success());
    assert!(Command::new(repo.join("tools/mc6809-decb-clang")).args(["-mcpu=mc6809","-c"])
        .arg(here.join("src/audio.S")).arg("-o").arg(&audio).status().unwrap().success());
    assert!(Command::new(repo.join("tools/mc6809-decb-clang")).args(["-mcpu=mc6809","-c"])
        .arg(here.join("src/lettering.S")).arg("-o").arg(&lettering).status().unwrap().success());
    assert!(Command::new(repo.join(".sources/mc6809/bin/llvm-ar")).arg("rcs")
        .arg(archive).arg(object).arg(audio).arg(lettering).status().unwrap().success());
    println!("cargo:rustc-link-search=native={}",out.display());
    println!("cargo:rustc-link-lib=static=patrol_blit");
    println!("cargo:rerun-if-changed=../../tools/sprite_experiment_codegen.py");
    println!("cargo:rerun-if-changed=src/audio.S");
    println!("cargo:rerun-if-changed=src/lettering.S");
}
