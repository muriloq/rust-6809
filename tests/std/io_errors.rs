#[macro_use]mod support;
fn main(){let _=support::input();let e=std::io::Error::other("detail");assert_eq!(e.to_string(),"detail");assert_eq!(e.kind(),std::io::ErrorKind::Other);assert!(e.get_ref().is_some());support::done("io_errors");}
