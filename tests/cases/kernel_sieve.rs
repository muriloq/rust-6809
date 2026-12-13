#[inline(never)]
#[unsafe(export_name="kernel_run")]
pub extern "C" fn run(a:u16,b:u16,_:u16)->u32 {
 let limit=32+(a%225) as usize;let mut composite=[false;256];let mut p=2;
 while p*p<limit {
  if !composite[p] {let mut j=p*p;while j<limit {composite[j]=true;j+=p;}}
  p+=1;
 }
 let mut count=0u16;let mut sum=0u16;
 for i in 2..limit {if !composite[i] {count+=1;sum=sum.wrapping_add(i as u16);}}
 ((count as u32)<<16)|(sum^b) as u32
}
