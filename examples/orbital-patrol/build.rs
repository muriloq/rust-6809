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
    let mode = if sg24 { "sg24-orig" } else if env::var_os("CARGO_FEATURE_PMODE4").is_some() {
        "pmode4"
    } else { "pmode3" };
    let alternate = mode == "pmode3" && env::var_os("CARGO_FEATURE_PMODE3_ALTERNATE_PALETTE").is_some();
    let palette_args = if alternate { &["--alternate-palette"][..] } else { &[] };
    assert!(Command::new("python3").current_dir(&repo)
        .arg("tools/pack_orbital_art.py").arg(mode).arg(out.join("art.bin")).args(palette_args)
        .status().unwrap().success());
    let repeat = if !sg24 || env::var_os("CARGO_FEATURE_SG24_DOUBLE").is_some() { 2 }
        else if env::var_os("CARGO_FEATURE_SG24_TRIPLE").is_some() { 3 }
        else if env::var_os("CARGO_FEATURE_SG24_SQUARE").is_some() { 4 }
        else { 1 };
    let generator = if sg24 {
        format!("generate('sg24',sys.argv[1],sizes=(4,16,32),row_repeat={repeat})")
    } else {
        "generate('pmode3',sys.argv[1],sizes=(8,16,32))".to_owned()
    };
    let script = format!("import sys;sys.path.insert(0,'tools');from sprite_experiment_codegen import generate;{generator}");
    assert!(Command::new("python3").current_dir(&repo).args(["-c",&script])
        .arg(&source).status().unwrap().success());
    assert!(Command::new("python3").current_dir(&repo)
        .arg("tools/pack_orbital_hud.py").arg(mode).arg(&source).arg(out.join("earth.bin")).arg(repeat.to_string()).args(palette_args)
        .status().unwrap().success());
    assert!(Command::new(repo.join("tools/mc6809-decb-clang")).args(["-mcpu=mc6809","-c"])
        .arg(source).arg("-o").arg(&object).status().unwrap().success());
    let mut music = Command::new(repo.join("tools/mc6809-decb-clang"));
    if env::var_os("CARGO_FEATURE_TRIANGLE_MUSIC").is_some() {
        music.arg(format!("-DORBITAL_TRIANGLES=\"{}\"", here.join("generated/mars-triangles.bin").display()));
    }
    if env::var_os("CARGO_FEATURE_WAVETABLE_MUSIC").is_some() {
        music.arg("-DORBITAL_VIOLIN=1");
    }
    if env::var_os("CARGO_FEATURE_SQUARE_MUSIC").is_some() {
        music.arg("-DORBITAL_SQUARE=1");
    }
    assert!(music.args(["-mcpu=mc6809","-c"])
        .arg(format!("-DORBITAL_PCM=\"{}\"",here.join("generated/mars-pcm.bin").display()))
        .arg(format!("-DORBITAL_SCORE=\"{}\"",here.join("generated/mars.bin").display()))
        .arg(here.join("src/audio.S")).arg("-o").arg(&audio).status().unwrap().success());
    assert!(Command::new(repo.join("tools/mc6809-decb-clang")).args(["-mcpu=mc6809","-c"])
        .arg(here.join("src/lettering.S")).arg("-o").arg(&lettering).status().unwrap().success());
    assert!(Command::new(repo.join(".sources/mc6809/bin/llvm-ar")).arg("rcs")
        .arg(archive).arg(object).arg(audio).arg(lettering).status().unwrap().success());
    println!("cargo:rustc-link-search=native={}",out.display());
    println!("cargo:rustc-link-lib=static=patrol_blit");
    println!("cargo:rerun-if-changed=../../tools/sprite_experiment_codegen.py");
    println!("cargo:rerun-if-changed=../../tools/pack_orbital_art.py");
    println!("cargo:rerun-if-changed=../../tools/pack_orbital_hud.py");
    println!("cargo:rerun-if-changed=assets/pmode3-alternate-sprites.json");
    println!("cargo:rerun-if-changed=../sprites/generated");
    println!("cargo:rerun-if-changed=src/audio.S");
    println!("cargo:rerun-if-changed=src/drum_track.inc");
    println!("cargo:rerun-if-changed=src/triangle_track.inc");
    println!("cargo:rerun-if-changed=src/violin_wave.inc");
    println!("cargo:rerun-if-changed=src/triangle_menu.inc");
    println!("cargo:rerun-if-changed=generated/mars-triangles.bin");
    println!("cargo:rerun-if-changed=generated/mars-pcm.bin");
    println!("cargo:rerun-if-changed=generated/mars.bin");
    println!("cargo:rerun-if-changed=src/lettering.S");
}
