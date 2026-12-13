pub fn run(a:u16,b:u16,c:u16)->u32 {
 let mut x=a;let mut y=b;
 for i in 0..(c&15) {
  if (i^a)&3==0 {continue;}
  for j in 0..8u16 {
   if (j^b)&7==3 {break;}
   if (i+j)&3==1 {continue;}
   x=x.wrapping_add(i.wrapping_mul(17)^j);y=y.rotate_left(1)^x;
   if c&0x100!=0 && (y&15)==7 {return ((x as u32)<<16)|y as u32;}
  }
  if (x&31)==19 {break;}
 }
 ((x as u32)<<16)|y as u32
}
