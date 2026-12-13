#[macro_use]mod support;
fn main(){let k=support::input();std::panic::set_hook(Box::new(|p|{assert_eq!(p.payload_as_str(),Some("value 75"));assert!(p.location().is_some());println!("PASS:panic_format");}));panic!("value {}",k);}
