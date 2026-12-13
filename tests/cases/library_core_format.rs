use core::fmt::{self,Write};
struct Buffer {bytes:[u8;40],len:usize}
impl Write for Buffer {
 fn write_str(&mut self,s:&str)->fmt::Result {
  if self.len+s.len()>40{return Err(fmt::Error);}
  self.bytes[self.len..self.len+s.len()].copy_from_slice(s.as_bytes());self.len+=s.len();Ok(())
 }
}
pub fn run(a:u16,b:u16,c:u16)->u32 {
 let x=((a as u32)<<16)|b as u32;let y=((b as u32)<<16)|a as u32;
 let mut buffer=Buffer{bytes:[0;40],len:0};write!(&mut buffer,"{:08x}:{}",x,y).unwrap();
 let i=((c%5)*4) as usize;u32::from_be_bytes([buffer.bytes[i],buffer.bytes[i+1],buffer.bytes[i+2],buffer.bytes[i+3]])
}
