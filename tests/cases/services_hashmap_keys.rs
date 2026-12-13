use coco_runtime::collections::HashMap;
#[cfg(target_arch="mc6809")]
#[global_allocator]
static HEAP:coco_runtime::arena::GlobalArena<1024,64>=unsafe{coco_runtime::arena::GlobalArena::new()};
pub fn run(a:u16,b:u16,_:u16)->u32{
 let mut map:HashMap<u16,u16>=HashMap::default();
 for i in 0..12u16 {map.insert(a.wrapping_add(i),b^i);}
 let mut sum=0;
 for i in 0..12u16 {let Some(&v)=map.get(&a.wrapping_add(i))else{return 0xffffffff;};if v!=b^i{return 0xfffffffe;}sum+=v as u32;}
 sum
}
