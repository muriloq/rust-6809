#[macro_use]mod support;use std::collections::HashSet;
fn main(){let k=support::input();let mut s=HashSet::new();assert!(s.insert(k));assert!(!s.insert(k));assert!(s.contains(&k));assert!(s.remove(&k));support::done("collections_hashset");}
