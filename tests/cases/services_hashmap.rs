use coco_runtime::collections::HashMap;
#[cfg(target_arch="mc6809")]
#[global_allocator]
static HEAP:coco_runtime::arena::GlobalArena<2048,128>=unsafe{coco_runtime::arena::GlobalArena::new()};
#[derive(PartialEq,Eq)]struct Key(u16);
impl core::hash::Hash for Key {fn hash<H:core::hash::Hasher>(&self,h:&mut H){h.write_u8(7);}}
pub fn run(a:u16,b:u16,_:u16)->u32{
 for _ in 0..3 {
  let mut map:HashMap<Key,u16>=HashMap::default();
  for i in 0..40u16 {if map.insert(Key(i),a.wrapping_add(i)^b).is_some(){return 2;}}
  for i in 0..40u16 {if map.get(&Key(i))!=Some(&(a.wrapping_add(i)^b)){return 3;}}
  for i in 0..20u16 {if map.remove(&Key(i*2))!=Some(a.wrapping_add(i*2)^b){return 4;}}
  for i in 0..20u16 {if map.insert(Key(i*2),b.wrapping_sub(i))!=None{return 5;}}
  if map.len()!=40{return 6;}
  for i in 0..40u16 {let expected=if i%2==0{b.wrapping_sub(i/2)}else{a.wrapping_add(i)^b};if map.get(&Key(i))!=Some(&expected){return 7;}}
 }
 1
}

#[cfg(target_arch="mc6809")] pub fn heap_used()->usize {unsafe{HEAP.used_bytes()}}
#[cfg(not(target_arch="mc6809"))] pub fn heap_used()->usize {0}
