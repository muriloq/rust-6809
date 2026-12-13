use coco_runtime::collections::BTreeMap;
#[cfg(target_arch="mc6809")]
#[global_allocator]
static HEAP:coco_runtime::arena::GlobalArena<1536,96>=unsafe{coco_runtime::arena::GlobalArena::new()};
pub fn run(a:u16,b:u16,_:u16)->u32{
 for _ in 0..3 {
  let mut map=BTreeMap::new();
  for i in (0..24u16).rev(){if map.insert(i,a.wrapping_add(i)^b).is_some(){return 2;}}
  if map.len()!=24{return 3;}
  for i in 0..24u16 {if map.get(&i)!=Some(&(a.wrapping_add(i)^b)){return 4;}if i%2==0&&map.remove(&i)!=Some(a.wrapping_add(i)^b){return 5;}}
  let mut next=1;for (&k,&v) in &map{if k!=next||v!=a.wrapping_add(k)^b{return 6;}next+=2;}
  if next!=25{return 7;}
 }
 1
}
