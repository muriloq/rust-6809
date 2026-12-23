//! Bounded 48-sample bell mixer; duplicate notes coalesce in the event bitset.
const STEP:[u16;8]=[8573,9624,10802,11444,12846,14419,16185,17146];
fn triangle(p:u16)->i16 {let a=(p>>10)as i16;if a<32{a-16}else{47-a}}
pub fn mix(notes:u8)->[u8;48] {let mut out=[32;48];let count=notes.count_ones().max(1)as i16;for (i,s)in out.iter_mut().enumerate(){let mut v=0i16;for (n,step)in STEP.iter().enumerate(){if notes&(1<<n)!=0 {let p=step.wrapping_mul(i as u16);v+=triangle(p)+triangle(p.wrapping_mul(7)/5)/3;}}*s=(32+v*(48-i as i16)/48/count).clamp(0,63)as u8;}out}
#[cfg(test)]mod tests {use super::*;#[test]fn notes(){for n in 0..8{let a=mix(1<<n);assert!(a.iter().all(|&x|x<64));assert_ne!(a,mix(0));if n>0{assert_ne!(a,mix(1<<(n-1)));}}}}
