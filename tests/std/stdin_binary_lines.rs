#[macro_use] mod support;
use std::io::{self, BufRead};
fn count<T,E:std::fmt::Display>(value:Result<T,E>)->T{support::must(value)}
fn main() {
    let input = io::stdin();
    let mut lock = input.lock();
    let mut line = String::new();
    assert_eq!(count(lock.read_line(&mut line)), 3);
    assert_eq!(line, "A\r\n");
    line.clear();
    assert_eq!(count(lock.read_line(&mut line)), 4);
    assert_eq!(line, "B\rC\n");
    line.clear();
    assert_eq!(count(lock.read_line(&mut line)), 2);
    assert_eq!(line, "D\r");
    assert_eq!(count(lock.read_line(&mut line)), 0);
    println!("PASS:stdin_binary_lines");
}
