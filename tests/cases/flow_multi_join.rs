pub fn run(a:u16,b:u16,c:u16)->u32 {
 let (mut w,mut x,mut y,mut z)=(a,b,a^b,a.wrapping_add(b));
 for i in 0..(c&15) {
  match (w^i)&3 {
   0=>{(w,x,y,z)=(x,y,z,w);},
   1=>{w=w.wrapping_add(y);x^=z;},
   2=>{(x,z)=(z,x);y=y.rotate_left(3);},
   _=>{(w,y)=(y,w);z=z.wrapping_sub(x);}
  }
  x=x.wrapping_add(i^0x101);z^=w.rotate_left(1);
 }
 ((w^y) as u32)<<16 | (x^z) as u32
}
