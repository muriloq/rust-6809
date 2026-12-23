#![feature(asm_experimental_arch)]

fn main() {
    let mut value = 65535u16;
    unsafe {
        std::arch::asm!("addd #1", inout("d") value, options(nomem, nostack));
    }
    assert_eq!(value, 0);
    println!("asm {}", value);
}
