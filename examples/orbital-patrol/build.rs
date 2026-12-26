use std::{env, path::PathBuf, process::Command};
#[path = "src/glyphs.rs"]
mod glyphs;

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
    let joystick = out.join("patrol_joystick.o");
    let ship = out.join("patrol_ship.o");
    let archive = out.join("libpatrol_blit.a");
    let sg24 = env::var_os("CARGO_FEATURE_SG24").is_some();
    let mode = if sg24 { "sg24-orig" } else if env::var_os("CARGO_FEATURE_PMODE4").is_some() {
        "pmode4"
    } else { "pmode3" };
    let alternate = mode == "pmode3" && env::var_os("CARGO_FEATURE_PMODE3_ALTERNATE_PALETTE").is_some();
    let enemies_only = if sg24 { &[] } else { &["--enemies-only"][..] };
    let palette_args = if alternate { &["--alternate-palette"][..] } else { &[] };
    assert!(Command::new("python3").current_dir(&repo)
        .arg("tools/pack_orbital_art.py").arg(mode).arg(out.join("art.bin")).args(palette_args).args(enemies_only)
        .status().unwrap().success());
    let repeat = if !sg24 || env::var_os("CARGO_FEATURE_SG24_DOUBLE").is_some() { 2 }
        else if env::var_os("CARGO_FEATURE_SG24_TRIPLE").is_some() { 3 }
        else if env::var_os("CARGO_FEATURE_SG24_SQUARE").is_some() { 4 }
        else { 1 };
    let generator = if sg24 {
        format!("generate('sg24',sys.argv[1],sizes=(4,16,32),row_repeat={repeat})")
    } else {
        let background = if mode == "pmode3" && !alternate { 0xaa } else { 0 };
        format!("generate('pmode3',sys.argv[1],sizes=(8,16,32),bitmap_background={background})")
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
        let score = here.join("generated/mars-triangles.bin");
        let bytes = std::fs::read(&score).unwrap();
        let steps = u16::from_be_bytes([bytes[8],bytes[9]]);
        music.arg(format!("-DORBITAL_TRIANGLES=\"{}\"", score.display()))
            .arg(format!("-DORBITAL_STEP_OFFSET={steps}"))
            .arg(format!("-DORBITAL_TIMPANI=\"{}\"", here.join("generated/mars-timpani.bin").display()));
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
    let mut glyphs = Command::new(repo.join("tools/mc6809-decb-clang"));
    glyphs.args(["-mcpu=mc6809","-c"]);
    if !sg24 {
        let (records, _) = glyphs::table();
        let mut font = Vec::with_capacity(records.len() * 7);
        for glyph in &records {
            for (row, pair) in glyph.masks.chunks_exact(2).enumerate() {
                let mask = u16::from_be_bytes([pair[0], pair[1]]);
                let mut bits = 0;
                for x in 0..5 {
                    if mask & (0xc000 >> (x * 2)) != 0 { bits |= 0x80 >> x; }
                }
                if row == 0 { bits |= pair[1] & 7; }
                font.push(bits);
            }
        }
        std::fs::write(out.join("orbital-font.bin"), font).unwrap();
        glyphs.arg("-DORBITAL_GLYPH_ADDRESS=0x4348");
    }
    if mode == "pmode3" {
        glyphs.arg("-DORBITAL_PMODE3");
    }
    if mode == "pmode4" {
        glyphs.arg("-DORBITAL_PMODE4")
            .arg(format!("-DORBITAL_ART=\"{}\"", out.join("art.bin").display()))
            .arg(format!("-DORBITAL_EARTH=\"{}\"", out.join("earth-runs.bin").display()));
    }
    assert!(glyphs.arg(here.join("src/lettering.S")).arg("-o").arg(&lettering)
        .status().unwrap().success());
    assert!(Command::new(repo.join("tools/mc6809-decb-clang")).args(["-mcpu=mc6809","-c"])
        .arg(here.join("src/joystick.S")).arg("-o").arg(&joystick).status().unwrap().success());
    let mut archiver = Command::new(repo.join(".sources/mc6809/bin/llvm-ar"));
    archiver.arg("rcs").arg(archive).arg(object).arg(audio).arg(lettering).arg(joystick);
    if !sg24 {
        let background = if mode == "pmode3" && !alternate { 0xaa } else { 0 };
        let mut assembler = Command::new(repo.join("tools/mc6809-decb-clang"));
        assembler.args(["-mcpu=mc6809", "-c", "-DORBITAL_SHIP_ADDRESS=0x4100", "-DORBITAL_KAIJU_ADDRESS=0x4540"])
            .arg(format!("-DORBITAL_SHIP_BACKGROUND={background}"));
        if mode == "pmode4" { assembler.arg("-DORBITAL_PMODE4"); }
        assert!(assembler.arg(here.join("src/ship.S")).arg("-o").arg(&ship).status().unwrap().success());
        archiver.arg(ship);
    }
    assert!(archiver.status().unwrap().success());
    println!("cargo:rustc-link-search=native={}",out.display());
    println!("cargo:rustc-link-lib=static=patrol_blit");
    println!("cargo:rerun-if-changed=../../tools/sprite_experiment_codegen.py");
    println!("cargo:rerun-if-changed=../../tools/pack_orbital_art.py");
    println!("cargo:rerun-if-changed=assets/pmode3-enemies.json");
    println!("cargo:rerun-if-changed=assets/pmode3-alternate-sprites.json");
    println!("cargo:rerun-if-changed=assets/pmode4-enemies.json");
    println!("cargo:rerun-if-changed=../../tools/pack_orbital_hud.py");
    println!("cargo:rerun-if-changed=../sprites/generated");
    println!("cargo:rerun-if-changed=src/audio.S");
    println!("cargo:rerun-if-changed=src/drum_track.inc");
    println!("cargo:rerun-if-changed=src/triangle_track.inc");
    println!("cargo:rerun-if-changed=src/violin_wave.inc");
    println!("cargo:rerun-if-changed=src/triangle_menu.inc");
    println!("cargo:rerun-if-changed=generated/mars-triangles.bin");
    println!("cargo:rerun-if-changed=generated/mars-timpani.bin");
    println!("cargo:rerun-if-changed=generated/mars-pcm.bin");
    println!("cargo:rerun-if-changed=generated/mars.bin");
    println!("cargo:rerun-if-changed=src/lettering.S");
    println!("cargo:rerun-if-changed=src/glyphs.rs");
    println!("cargo:rerun-if-changed=src/ship.S");
    println!("cargo:rerun-if-changed=src/artifact_phase.inc");
    println!("cargo:rerun-if-changed=src/joystick.S");
}
