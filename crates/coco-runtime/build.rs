fn main() {
    println!("cargo:rustc-check-cfg=cfg(coco_all_ram)");
    println!("cargo:rerun-if-env-changed=COCO_PLATFORM_ARCHIVE");
    if let Some(path) = std::env::var_os("COCO_PLATFORM_ARCHIVE") {
        let path = std::path::PathBuf::from(path);
        println!("cargo:rerun-if-changed={}", path.display());
        println!("cargo:rustc-link-search=native={}", path.parent().unwrap().display());
    }
}
