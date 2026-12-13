#![no_std]
#![crate_type="lib"]
#![feature(f128)]
// By-value calls, constants, selection and loop-carried wide values.
#[inline(never)]
fn operation(a:f128,b:f128)->f128 {a+b}
#[unsafe(no_mangle)]
pub fn wide_join(mut a:f128,b:f128,count:u8)->f128 {
 for i in 0..(count&3) {
  a=if i&1==0 {operation(a,b)} else {operation(b,a)};
 }
 operation(a,1.0f128)
}
#[unsafe(no_mangle)] pub fn wide_sub(a:f128,b:f128)->f128 {a-b}
#[unsafe(no_mangle)] pub fn wide_mul(a:f128,b:f128)->f128 {a*b}
#[unsafe(no_mangle)] pub fn wide_div(a:f128,b:f128)->f128 {a/b}
