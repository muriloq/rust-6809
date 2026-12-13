#[inline(never)]
#[unsafe(export_name="kernel_run")]
pub extern "C" fn run(a:u16,b:u16,c:u16)->u32 {
 let mut data=[0xdeadu16;16];let n=(b%17) as usize;let mut state=a;
 for i in 0..n {
  state=state.wrapping_mul(25173).wrapping_add(13849);
  data[i]=match c&3 {0=>state,1=>i as u16,2=>(n-i) as u16,_=>state&3};
 }
 for i in 1..n {let key=data[i];let mut j=i;while j>0&&data[j-1]>key {data[j]=data[j-1];j-=1;} data[j]=key;}
 let index=(((c>>4)&7)*2) as usize;
 ((data[index] as u32)<<16)|data[index+1] as u32
}
