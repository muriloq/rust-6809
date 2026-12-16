#![no_std]
extern crate alloc;
use alloc::collections::BTreeMap;

// Size-optimized BTreeMap operation adapters for the no_std API regressions.
// Disk BASIC O0 caller stays inside its 16 KiB writable region.
#[inline(never)]
pub fn btreemap_range_case(a:u16,b:u16,c:u16)->u32{
 let mut map=BTreeMap::new();
 for i in 0..12u16 { let key=(a.wrapping_add(i*3)&63)as u8; map.insert(key,a.wrapping_add(i*257)^b); }
 let low=(c&63)as u8;let high=((low as u16+(b&15)).min(64))as u8;
 let(mut digest,mut count)=(0u32,0u32);
 for(&key,&value)in map.range(low..high){digest=digest.wrapping_mul(33).wrapping_add(((key as u32)<<16)|value as u32);count+=1;}
 digest^((count<<24)|((map.len()as u32)<<16))^c as u32
}

#[inline(never)]
pub fn btreemap_retain_case(a:u16,b:u16,c:u16)->u32{
 let mut map=BTreeMap::new();let base=(a&31)as u8;
 for i in 0..12u8{map.insert(base.wrapping_add(i),a.wrapping_add(i as u16*257)^b);}
 map.retain(|key,_|((*key^(c as u8))&1)==(b as u8&1));
 let mut digest=0u32;for(&key,&value)in map.iter(){digest=digest.wrapping_mul(33).wrapping_add(((key as u32)<<16)|value as u32);}
 digest^((map.len()as u32)<<24)^((base as u32)<<8)^c as u32
}

#[inline(never)]
pub fn btreemap_split_off_case(a:u16,b:u16,c:u16)->u32{
 let base=(a&31)as u8;let mut map=BTreeMap::new();
 for i in 0..12u8{let key=base.wrapping_add(i);map.insert(key,a.wrapping_add(i as u16*257)^b);}
 let pivot=(c&63)as u8;let upper=map.split_off(&pivot);let mut digest=0u32;
 for(&key,&value)in map.iter().chain(upper.iter()){digest=digest.wrapping_mul(33).wrapping_add(((key as u32)<<16)|value as u32);}
 digest^((map.len()as u32)<<24)^((upper.len()as u32)<<16)^((pivot as u32)<<8)^c as u32
}

#[inline(never)]
pub fn btreemap_append_case(a:u16,b:u16,c:u16)->u32{
 let left_base=(a&31)as u8;let right_base=(b&31)as u8;let mut left=BTreeMap::new();let mut right=BTreeMap::new();
 for i in 0..4u8{left.insert(left_base.wrapping_add(i),(a as u8).wrapping_add(i*3));right.insert(right_base.wrapping_add(i),(b as u8).wrapping_add(i*5));}
 left.append(&mut right);
 let first=left.get(&left_base).copied().unwrap_or(0xff)as u32;
 let second=left.get(&right_base).copied().unwrap_or(0xff)as u32;
 ((left.len()as u32)<<24)|((right.is_empty()as u32)<<16)|(first<<8)|second^c as u32
}

#[inline(never)]
pub fn btreemap_remove_entry_case(a:u16,b:u16,c:u16)->u32{
 let base=(a&31)as u8;let mut map=BTreeMap::new();
 for i in 0..12u8{let key=base.wrapping_add(i);map.insert(key,a.wrapping_add(i as u16*257)^b);}
 let key=(c&63)as u8;let removed=map.remove_entry(&key);let removed_word=removed.map(|(k,v)|((k as u32)<<16)|v as u32).unwrap_or(0xffff_ffff);
 let mut digest=0u32;for(&k,&v)in map.iter(){digest=digest.wrapping_mul(33).wrapping_add(((k as u32)<<16)|v as u32);}
 digest^removed_word^((map.len()as u32)<<24)^c as u32
}

#[inline(never)]
pub fn btreemap_pop_extremes_case(a:u16,b:u16,c:u16)->u32{
 let base=(a&31)as u8;let mut map=BTreeMap::new();
 for i in 0..12u8{let key=base.wrapping_add(i);map.insert(key,a.wrapping_add(i as u16*257)^b);}
 let first=map.pop_first().map(|(k,v)|((k as u32)<<16)|v as u32).unwrap_or(0xffff_ffff);
 let last=map.pop_last().map(|(k,v)|((k as u32)<<16)|v as u32).unwrap_or(0xffff_fffe);
 let mut digest=0u32;for(&k,&v)in map.iter(){digest=digest.wrapping_mul(33).wrapping_add(((k as u32)<<16)|v as u32);}
 digest^first.rotate_left(3)^last.rotate_left(11)^((map.len()as u32)<<24)^c as u32
}
