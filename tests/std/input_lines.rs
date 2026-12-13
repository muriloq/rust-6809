#[macro_use]mod support;use std::io::BufRead;
fn main(){let input=std::io::stdin();let mut lock=input.lock();let mut line=String::new();assert_eq!(support::must(lock.read_line(&mut line)),3);assert_eq!(line,"KL\n");drop(lock);let mut out=std::io::stdout().lock();use std::io::Write;support::must(out.write_all(b"PASS:input_lines\n"));}
