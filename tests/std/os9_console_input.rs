#[path = "runtime_os9_console_input.rs"]
mod exercise;
use std::io::Read;
fn main() {
    let mut input = [0u8; 6];
    std::io::stdin().read_exact(&mut input).unwrap();
    let a = u16::from_be_bytes([input[0], input[1]]);
    let b = u16::from_be_bytes([input[2], input[3]]);
    let c = u16::from_be_bytes([input[4], input[5]]);
    let result = exercise::run(a, b, c);
    assert_eq!(result, 0x0041006a);
    #[cfg(not(target_os = "os9"))]
    {
        let mut tail = [0; 4];
        std::io::stdin().read_exact(&mut tail).unwrap();
        assert_eq!(tail, [0x52, 0, 0xff, 0x0d]);
    }
    println!("PASS:os9_console_input_std");
}
