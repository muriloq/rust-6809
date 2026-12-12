// Oracle-quality regression: the previous fill repeated every 256 bytes and
// could not distinguish a copy pointer that wrapped within its original page.
include!("../cases/memory_page_crossing.rs");
fn main() {
    for a in [0, 255, 0x8000] {
        for b in [0, 0x55] {
            for i in 0..288 {
                assert_ne!(pattern(a, b, i), pattern(a, b, i + 256));
            }
        }
    }
}
