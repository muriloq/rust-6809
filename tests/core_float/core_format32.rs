use core::fmt::{self,Write};
struct Buffer{bytes:[u8;32],len:usize}
impl Write for Buffer{fn write_str(&mut self,s:&str)->fmt::Result{if self.len+s.len()>32{return Err(fmt::Error);}self.bytes[self.len..self.len+s.len()].copy_from_slice(s.as_bytes());self.len+=s.len();Ok(())}}
const BITS:&[u32]=&[0x0,0x80000000,0x3fa00000,0x3fe00000,0x42968000,0xc1480000,0x7f800000,0xff800000,0x7fc00000];
pub fn run(a:u16,b:u16,c:u16)->u32{let value=f32::from_bits(BITS[(a as usize)%BITS.len()]^(c as u32));let mut out=Buffer{bytes:[0;32],len:0};write!(&mut out,"{:.1}",value).unwrap();if b==65535{return out.len as u32;}let p=(b as usize)*4;u32::from_be_bytes([out.bytes[p],out.bytes[p+1],out.bytes[p+2],out.bytes[p+3]])}
