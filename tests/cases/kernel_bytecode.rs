static PROGRAM:[u8;10]=[0,5,1,3,2,7,3,2,4,0];
#[inline(never)]
#[unsafe(export_name="kernel_run")]
pub extern "C" fn run(a:u16,b:u16,c:u16)->u32 {
 let (mut x,mut y,mut z)=(a,b,a^b);let mut ip=0usize;
 for _ in 0..(c&63) {
  let op=PROGRAM[ip*2];let arg=PROGRAM[ip*2+1] as u16;let mut next=(ip+1)%5;
  match op {
   0=>x=x.wrapping_add(arg),1=>y^=x.wrapping_add(arg),2=>x=x.rotate_left(arg as u32),
   3=>if y&1!=0 {next=(arg%5) as usize;},
   _=>{z=z.wrapping_add(x^y).wrapping_add(b);next=0;}
  }
  ip=next;
 }
 (((x^z) as u32)<<16)|y as u32
}
