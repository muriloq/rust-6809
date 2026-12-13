#[inline(never)] fn add(a:u16,b:u16)->u16 {a.wrapping_add(b)}
#[inline(never)] fn mix(a:u16,b:u16)->u16 {a.rotate_left(3)^b}
#[inline(never)] fn sub(a:u16,b:u16)->u16 {a.wrapping_sub(b).rotate_left(1)}
static OPS:[fn(u16,u16)->u16;3]=[add,mix,sub];
#[inline(never)] fn nested(f:fn(u16,u16)->u16,g:fn(u16,u16)->u16,a:u16,b:u16)->u16 {f(g(a,b),b.wrapping_add(0x101))}
pub fn run(a:u16,b:u16,c:u16)->u32 {
 let (mut x,mut y,mut z)=(a,b,a^b^0xa55a);
 for i in 0..(c&15) {
  let f=unsafe { core::ptr::read_volatile(OPS.as_ptr().add(((x^i)%3) as usize)) };
  let g=unsafe { core::ptr::read_volatile(OPS.as_ptr().add(((y^i)%3) as usize)) };
  let keep=x.wrapping_add(z).rotate_left(5);
  let out=nested(f,g,x,y);
  x=y^keep; y=out.wrapping_add(z); z=z.rotate_left(1)^out;
 }
 ((x as u32)<<16)|(y^z) as u32
}
