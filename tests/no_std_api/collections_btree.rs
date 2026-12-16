extern crate alloc;
use alloc::collections::BTreeMap;
#[cfg(target_arch="mc6809")]
#[global_allocator]static HEAP:coco_runtime::arena::GlobalArena<256,16>=unsafe{coco_runtime::arena::GlobalArena::new()};
use api_verifier::Value;
#[inline(never)]fn exercise(a:u16,b:u16,c:u16)->u32{
 api_verifier::reset();let mut map=BTreeMap::new();let mut model=[0u16;16];let mut present=[false;16];
 for i in 0..20u16{
  let key=(a.wrapping_add(i*5)^b)&15;let value=a.wrapping_add(i*17)^b;
  let old=map.insert(key,Value{value});
  if old.as_ref().map(|v|v.value)!=if present[key as usize]{Some(model[key as usize])}else{None}{return 0xbad42001;}
  model[key as usize]=value;present[key as usize]=true;
 }
 let key=c&15;map.entry(key).and_modify(|v|v.value^=c);model[key as usize]^=c;
 let other=key^15;if let Some(v)=map.get_mut(&other){v.value=v.value.wrapping_add(b);}else{return 0xbad42002;}
 model[other as usize]=model[other as usize].wrapping_add(b);
 for key in 0..16u16{if key&1==c&1{
  let old=map.remove(&key);if old.as_ref().map(|v|v.value)!=Some(model[key as usize]){return 0xbad42003;}present[key as usize]=false;
 }}
 api_verifier::finish(&mut map,&model,&present)
}
pub fn run(a:u16,b:u16,c:u16)->u32{let value=exercise(a,b,c);
 #[cfg(target_arch="mc6809")]if unsafe{HEAP.used_bytes()}!=0{return 0xbad42008;}
 value
}
