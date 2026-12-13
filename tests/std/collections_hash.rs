#[macro_use]mod support;use std::collections::{HashMap,HashSet};
fn main(){let k=support::input();let mut m=HashMap::new();m.insert(1u8,k);*m.entry(1).or_insert(0)+=1;assert_eq!(m.remove(&1),Some(k+1));drop(m);support::done("collections_hash");}
