// Shared arithmetic bodies: target and host use the same Rust operations.
#[cfg(quad_add)]
#[inline(never)]
pub fn operation(a:f128,b:f128)->f128 {a+b}
#[cfg(quad_sub)]
#[inline(never)]
pub fn operation(a:f128,b:f128)->f128 {a-b}
#[cfg(quad_mul)]
#[inline(never)]
pub fn operation(a:f128,b:f128)->f128 {a*b}
#[cfg(quad_div)]
#[inline(never)]
pub fn operation(a:f128,b:f128)->f128 {a/b}
