#![feature(alloc_error_hook)]
#[macro_use]mod support;
fn main(){let k=support::input();support::arm_oom();std::alloc::set_alloc_error_hook(|l|{assert_eq!(l.size(),30000);println!("PASS:oom_hook");});let mut v=Vec::<u8>::new();v.resize(30000,k);panic!("allocation should fail");}
