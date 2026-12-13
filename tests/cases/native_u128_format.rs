use core::fmt::{self,Write};
struct Buffer {bytes:[u8;40],len:usize}
impl Write for Buffer {
 fn write_str(&mut self,s:&str)->fmt::Result {
  if self.len+s.len()>40{return Err(fmt::Error);}
  self.bytes[self.len..self.len+s.len()].copy_from_slice(s.as_bytes());self.len+=s.len();Ok(())
 }
}
pub fn run(a:u16,b:u16,c:u16)->u32 {
 let mut bytes=if c&64!=0{[0u8;16]}else{[255u8;16]};
 bytes[0]=(a>>8) as u8;bytes[1]=a as u8;bytes[14]=(b>>8) as u8;bytes[15]=b as u8;
 let value=u128::from_be_bytes(bytes);let mut buffer=Buffer{bytes:[0;40],len:0};
 let status=if c&32!=0 {write!(&mut buffer,"{}",value as i128)}else{write!(&mut buffer,"{}",value)};
 if status.is_err(){return 0xbadf0128;}
 let i=((c%16)%10*4) as usize;u32::from_be_bytes([buffer.bytes[i],buffer.bytes[i+1],buffer.bytes[i+2],buffer.bytes[i+3]])
}
