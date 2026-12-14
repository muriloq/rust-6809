// Tandy Level II needs SS.Attr; a successful SS.FD call may leave DIR set.
#[macro_use] mod support;
use std::{fs, io::ErrorKind};
fn main() {
    let input = support::input();
    support::must(fs::create_dir("EMPTY"));
    support::must(fs::remove_dir("EMPTY"));
    assert!(!support::must(fs::exists("EMPTY")));
    support::must(fs::create_dir("KEEP"));
    support::must(fs::write("KEEP/DATA", [input, 0, 255]));
    assert_eq!(fs::remove_dir("KEEP").err().unwrap().kind(), ErrorKind::DirectoryNotEmpty);
    assert!(support::must(fs::metadata("KEEP")).is_dir());
    assert_eq!(support::must(fs::read("KEEP/DATA")), [input, 0, 255]);
    support::must(fs::remove_file("KEEP/DATA"));
    support::must(fs::remove_dir("KEEP"));
    assert!(!support::must(fs::exists("KEEP")));
    support::done("os9_remove_dir");
}
