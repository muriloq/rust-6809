extern crate alloc;
use alloc::collections::BTreeMap;

#[cfg(target_arch="mc6809")]
#[global_allocator]
static HEAP:coco_runtime::arena::GlobalArena<256,16>=unsafe{coco_runtime::arena::GlobalArena::new()};

#[inline(never)]
fn exercise(a:u16,b:u16,c:u16)->u32{
 let map_layout=core::mem::size_of::<BTreeMap<u8,u16>>();
 let map_align=core::mem::align_of::<BTreeMap<u8,u16>>();
 if map_layout<core::mem::size_of::<usize>()||!map_align.is_power_of_two(){return 0xbad42104;}
 let mut map=BTreeMap::new();
 let mut values=[0u16;8];
 for i in 0..8u16{
  let key=(a as u8).wrapping_add(i as u8);
  let value=a.wrapping_add(i.wrapping_mul(257))^b;
  values[i as usize]=value;
  map.insert(key,value);
 }
 map.retain(|key,value|((*key as u16^*value^c)&1)==0);
 let mut count=0usize;let mut digest=0u32;
 for i in 0..8u16{
  let key=(a as u8).wrapping_add(i as u8);
  let keep=((key as u16^values[i as usize]^c)&1)==0;
  if map.get(&key).copied()!=if keep{Some(values[i as usize])}else{None}{return 0xbad42101;}
  if keep{count+=1;}
 }
 if map.len()!=count{return 0xbad42102;}
 for(&key,&value)in &map{digest=digest.wrapping_mul(33).wrapping_add(((key as u32)<<16)|value as u32);}
 drop(map);
 digest^count as u32
}

pub fn run(a:u16,b:u16,c:u16)->u32{
 let result=exercise(a,b,c);
 #[cfg(target_arch="mc6809")]
 if unsafe{HEAP.used_bytes()}!=0{return 0xbad42103;}
 result
}
