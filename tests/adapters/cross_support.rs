#![no_std]
#[repr(C)]
pub struct Pair {pub left:u16,pub right:u16}
#[inline(never)]
pub fn combine(pair:Pair,extra:u16)->Pair {
 Pair{left:pair.right.wrapping_add(extra),right:pair.left.rotate_left(5)^extra}
}
