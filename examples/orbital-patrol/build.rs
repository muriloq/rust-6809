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
    let sg24 = env::var_os("CARGO_FEATURE_SG24").is_some();
    let native = env::var_os("CARGO_FEATURE_SG24_NATIVE").is_some();
    let mode = if native { "sg24-native" } else if sg24 { "sg24" } else if env::var_os("CARGO_FEATURE_PMODE4").is_some() {
        "pmode4"
    } else { "pmode3" };
    assert!(Command::new("python3").current_dir(&repo)
        .arg("tools/pack_orbital_art.py").arg(mode).arg(out.join("art.bin"))
        .status().unwrap().success());
    // Each PMODE 4 logical pixel is a doubled pair of bits, with the
    // same byte shifts and two scanline repeats as PMODE 3.
    let generator = if native {
        "generate('sg24',sys.argv[1],sizes=(4,16,32),row_repeat=1)"
    } else if sg24 {
        "generate('sg24',sys.argv[1],sizes=(4,8,16),row_repeat=2)"
    } else {
        "generate('pmode3',sys.argv[1],sizes=(8,16,32))"
    };
    let script = format!("import sys;sys.path.insert(0,'tools');from sprite_experiment_codegen import generate;{generator}");
    assert!(Command::new("python3").current_dir(&repo).args(["-c",&script])
        .arg(&source).status().unwrap().success());
    assert!(Command::new(repo.join("tools/mc6809-decb-clang")).args(["-mcpu=mc6809","-c"])
        .arg(source).arg("-o").arg(&object).status().unwrap().success());
    assert!(Command::new(repo.join("tools/mc6809-decb-clang")).args(["-mcpu=mc6809","-c"])
        .arg(format!("-DORBITAL_PCM=\"{}\"",here.join("generated/mars-pcm.bin").display()))
        .arg(here.join("src/audio.S")).arg("-o").arg(&audio).status().unwrap().success());
    assert!(Command::new(repo.join("tools/mc6809-decb-clang")).args(["-mcpu=mc6809","-c"])
        .arg(here.join("src/lettering.S")).arg("-o").arg(&lettering).status().unwrap().success());
    assert!(Command::new(repo.join(".sources/mc6809/bin/llvm-ar")).arg("rcs")
        .arg(archive).arg(object).arg(audio).arg(lettering).status().unwrap().success());
    println!("cargo:rustc-link-search=native={}",out.display());
    println!("cargo:rustc-link-lib=static=patrol_blit");
    println!("cargo:rerun-if-changed=../../tools/sprite_experiment_codegen.py");
    println!("cargo:rerun-if-changed=../../tools/pack_orbital_art.py");
    println!("cargo:rerun-if-changed=../sprites/generated");
    println!("cargo:rerun-if-changed=src/audio.S");
    println!("cargo:rerun-if-changed=generated/mars-pcm.bin");
    println!("cargo:rerun-if-changed=src/lettering.S");
}
