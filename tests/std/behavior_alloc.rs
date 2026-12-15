#[macro_use]mod support;
fn main(){
 let seed=support::input();let keep=vec![seed,13,255];
 let mut overflow=Vec::<u16>::new();assert!(overflow.try_reserve_exact(usize::MAX).is_err());assert!(overflow.is_empty());
 support::arm_oom();let mut failed=Vec::<u8>::new();assert!(failed.try_reserve_exact(30000).is_err());assert_eq!(failed.capacity(),0);
 assert_eq!(keep,[seed,13,255]);drop(keep);
 for i in 0..32u8{let mut v=Vec::new();assert!(v.try_reserve_exact(16).is_ok());for j in 0..16u8{v.push(i^j^seed);}for j in 0..16u8{assert_eq!(v[j as usize],i^j^seed);}}
 support::done("behavior_alloc");
}
