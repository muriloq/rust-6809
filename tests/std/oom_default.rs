#[macro_use]mod support;
fn main(){let k=support::input();support::arm_oom();let mut v=Vec::new();v.resize(30000,k);panic!("allocation unexpectedly succeeded");}
