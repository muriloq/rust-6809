#![no_std]
extern crate alloc;
use alloc::collections::BTreeMap;
use alloc::collections::BTreeSet;
use core::cell::UnsafeCell;
struct Counter(UnsafeCell<u16>);
// Test executables invoke run sequentially; no interrupt/signal handler touches
// this private counter. It is reset before constructing any Value.
unsafe impl Sync for Counter {}
static DROPS:Counter=Counter(UnsafeCell::new(0));
pub fn reset(){unsafe{*DROPS.0.get()=0;}}
pub fn drops()->u16{unsafe{*DROPS.0.get()}}
pub struct Value{pub value:u16}
impl Drop for Value{fn drop(&mut self){unsafe{*DROPS.0.get()+=1;}}}
// Checker dependency is compiled for size. The mutation driver stays at the
// requested O0/O2 level. It passes actual map state over a crate boundary.
#[inline(never)]
pub fn finish(map:&mut BTreeMap<u16,Value>,model:&[u16;16],present:&[bool;16])->u32{
 let mut index=0usize;let mut digest=0u32;
 for(&key,value)in map.iter(){while index<16&&!present[index]{index+=1;}
  if index>=16||key as usize!=index||value.value!=model[index]{return 0xbad42004;}
  digest=digest.wrapping_mul(33).wrapping_add(((key as u32)<<16)|value.value as u32);index+=1;
 }
 for key in 0..16u16{if map.get(&key).map(|v|v.value)!=if present[key as usize]{Some(model[key as usize])}else{None}{return 0xbad42005;}}
 if map.len()!=8{return 0xbad42006;}map.clear();if !map.is_empty()||drops()!=20{return 0xbad42007;}
 digest^drops()as u32
}

// Size-optimized BTreeSet API probes for Disk BASIC. The O0 test executable
// calls these out-of-line adapters so large generic tree operations do not
// exceed the 16 KiB writable window below BASIC ROM.
#[inline(never)]
pub fn btreeset_retain_case(a:u16,b:u16,c:u16)->u32{
 let mut set=BTreeSet::new();let base=(a&7)as u8;
 for i in 0..((c as u8&7).min(6)){set.insert(base.wrapping_add(i));}
 let parity=(b^c)as u8&1;set.retain(|value|value&1==parity);
 let mut mask=0u32;for i in 0..6u8{if set.contains(&base.wrapping_add(i)){mask|=1<<i;}}
 mask^((set.len()as u32)<<24)^((a as u32)<<8)^b as u32^c as u32
}

#[inline(never)]
pub fn btreeset_split_off_case(a:u16,b:u16,c:u16)->u32{
 let mut set=BTreeSet::new();let base=(a&7)as u8;
 for i in 0..((a>>3)as u8&7){set.insert(base.wrapping_add(i));}
 let split_at=(b^c)as u8;let upper=set.split_off(&split_at);
 (set.len()as u32)|((upper.len()as u32)<<8)|((set.contains(&base)as u32)<<16)
  |((upper.contains(&base.wrapping_add(5))as u32)<<17)|((split_at as u32)<<24)
}

#[inline(never)]
pub fn btreeset_append_case(a:u16,b:u16,c:u16)->u32{
 let left_key=(a&31)as u8;let right_key=(b&31)as u8;
 let mut left=BTreeSet::new();let mut right=BTreeSet::new();
 for i in 0..((a>>5)as u8&3){left.insert(left_key.wrapping_add(i));}
 for i in 0..((b>>5)as u8&3){right.insert(right_key.wrapping_add(i));}
 left.append(&mut right);
 (left.len()as u32)|((right.len()as u32)<<8)|((left.contains(&left_key)as u32)<<16)
  |((left.contains(&right_key)as u32)<<17)^((c as u32)<<24)
}

#[inline(never)]
pub fn btreeset_remove_case(a:u16,b:u16,c:u16)->u32{
 let base=(a&7)as u8;let target=base.wrapping_add((b&3)as u8);
 let count=(c as u8&7).min(6);let mut set=BTreeSet::new();for i in 0..count{set.insert(base.wrapping_add(i));}
 let removed=set.remove(&target);let present_after=set.contains(&target);
 (set.len()as u32)|((removed as u32)<<8)|((present_after as u32)<<9)
  |((target as u32)<<16)^c as u32
}

#[inline(never)]
pub fn btreeset_pop_extremes_case(a:u16,b:u16,c:u16)->u32{
 let base=(a&7)as u8;let count=(c as u8&7).min(6);let mut set=BTreeSet::new();
 for i in 0..count{set.insert(base.wrapping_add(i));}
 let first=set.pop_first();let last=set.pop_last();
 let first_value=first.unwrap_or(0xfe);let last_value=last.unwrap_or(0xfd);
 ((first_value as u32)|((last_value as u32)<<8)|((set.len()as u32)<<16)
  |((first.is_some()as u32)<<24)|((last.is_some()as u32)<<25))^((a^b)as u32)
}
