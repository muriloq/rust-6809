#[macro_use]mod support;
fn main(){let k=support::input();std::panic::set_hook(Box::new(|p|{assert_eq!(p.payload().downcast_ref::<u8>(),Some(&75));assert!(p.location().is_some());println!("PASS:panic_hook");}));std::panic::panic_any(k);}
