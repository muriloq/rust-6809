#[macro_use] mod support;
use std::io::{self, BufRead, Read};
fn main() {
    let input = io::stdin();
    let mut lock = input.lock();
    assert_eq!(lock.fill_buf().unwrap().first(), Some(&13));
    assert_eq!(lock.fill_buf().unwrap().first(), Some(&13));
    lock.read_exact(&mut []).unwrap();
    drop(lock);
    let mut first = [0; 4];
    (&input).read_exact(&mut first).unwrap();
    assert_eq!(first, [13, 10, 0, 255]);
    let mut lock = input.lock();
    for expected in 0..=255u8 {
        assert_eq!(lock.fill_buf().unwrap().first(), Some(&expected));
        let mut byte = [0];
        lock.read_exact(&mut byte).unwrap();
        assert_eq!(byte, [expected]);
    }
    assert!(lock.fill_buf().unwrap().is_empty());
    lock.read_exact(&mut []).unwrap();
    assert_eq!(lock.read_exact(&mut [0]).unwrap_err().kind(), io::ErrorKind::UnexpectedEof);
    println!("PASS:stdin_binary");
}
