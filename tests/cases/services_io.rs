use coco_runtime::io::{Error, Read, Write};
struct Pipe { position:u16, limit:u16 }
impl Write for Pipe {
 fn write(&mut self, bytes:&[u8])->Result<usize,Error> {let n=bytes.len().min(self.limit as usize);self.position+=n as u16;Ok(n)}
}
impl Read for Pipe {
 fn read(&mut self, bytes:&mut[u8])->Result<usize,Error> {let n=bytes.len().min(self.limit as usize);for b in &mut bytes[..n] {*b=self.position as u8;self.position+=1;}Ok(n)}
}
pub fn run(a:u16,b:u16,_:u16)->u32 {
 let mut pipe=Pipe{position:a,limit:b};let mut data=[0;7];
 if b==0 {return (pipe.write_all(&[1])==Err(Error::WriteZero) && pipe.read_exact(&mut data)==Err(Error::UnexpectedEof)) as u32;}
 if pipe.read_exact(&mut data).is_err() {return 0;}
 for i in 0..7 {if data[i]!=(a+i as u16) as u8 {return 0;}}
 if pipe.write_all(&data).is_err() {return 0;}
 (pipe.position==a+14) as u32
}
