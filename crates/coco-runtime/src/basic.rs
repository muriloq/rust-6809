//! Firmware-backed CoCo 1/2 drivers. Public BASIC vectors; no ROM revision code
//! copied here. IRQ callbacks must not call firmware or allocate.
use core::{marker::PhantomData,ptr::{read_volatile as read,write_volatile as write}};
use crate::critical;
unsafe extern "C"{fn coco_basic_putc(byte:u8);fn coco_basic_poll()->u8;fn coco_basic_joysticks(out:*mut u8);}
#[derive(Clone,Copy,Debug,PartialEq,Eq)]pub enum Error{NotInitialized,OutOfRange,Busy,UnsupportedSource}
pub struct Firmware{_local:PhantomData<*mut ()>}
#[derive(Clone,Copy,Debug,PartialEq,Eq)]pub struct Joysticks{pub right_x:u8,pub right_y:u8,pub left_x:u8,pub left_y:u8,pub buttons:u8}
impl Firmware{
 /// # Safety
 /// BASIC ROM/RAM must be live; own its console, keyboard, analog mux and PIAs
 /// exclusively. Do not use from IRQ/FIRQ/NMI callbacks or on ROM-banked RAM.
 /// Installed callbacks/guards must finish before returning to BASIC.
 pub unsafe fn claim()->Result<Self,Error>{
  let valid=critical::with(|_|unsafe{
   let ptr=|a:usize|u16::from_be_bytes([read(a as*const u8),read((a+1)as*const u8)]);
   [0xa000,0xa002,0xa00a].iter().all(|&a|(0xa000..0xc000).contains(&ptr(a)))&&
    read(0x010c as*const u8)==0x7e&&read(0x010f as*const u8)==0x7e&&(0x0400..0x0600).contains(&ptr(0x88))
  });
  if valid{Ok(Self{_local:PhantomData})}else{Err(Error::NotInitialized)}
 }
 pub fn write(&mut self,bytes:&[u8]){for &b in bytes{unsafe{coco_basic_putc(b);}}}
 pub fn poll_key(&mut self)->Option<u8>{match unsafe{coco_basic_poll()}{0=>None,v=>Some(v)}}
 pub fn clear(&mut self){critical::with(|_|unsafe{for a in 0x400..0x600{write(a as*mut u8,0x60);}write(0x88 as*mut u8,4);write(0x89 as*mut u8,0);});}
 pub fn cursor(&mut self,row:u8,col:u8)->Result<(),Error>{
  if row>=16||col>=32{return Err(Error::OutOfRange);}
  let b=(0x400u16+(row as u16)*32+col as u16).to_be_bytes();critical::with(|_|unsafe{write(0x88 as*mut u8,b[0]);write(0x89 as*mut u8,b[1]);});Ok(())
 }
 pub fn joysticks(&mut self)->Joysticks{let mut b=[0;5];unsafe{coco_basic_joysticks(b.as_mut_ptr());}Joysticks{right_x:b[0],right_y:b[1],left_x:b[2],left_y:b[3],buttons:b[4]}}
 /// Own the shared analog mux until the guard is dropped. This temporarily
 /// excludes joystick/keyboard firmware calls through this Firmware token.
 pub fn audio(&mut self)->Audio<'_>{
  let saved=critical::with(|_|unsafe{
   let ca=read(0xff01 as*const u8);let cb=read(0xff03 as*const u8);let gate=read(0xff23 as*const u8);let dac_ctrl=read(0xff21 as*const u8);
   write(0xff21 as*mut u8,dac_ctrl|4);let value=read(0xff20 as*const u8);
   write(0xff21 as*mut u8,dac_ctrl&!4);let ddr=read(0xff20 as*const u8);write(0xff20 as*mut u8,ddr|0xfc);write(0xff21 as*mut u8,dac_ctrl|4);
   write(0xff01 as*mut u8,ca&!8);write(0xff03 as*mut u8,cb&!8);write(0xff23 as*mut u8,gate|8);
   [ca,cb,gate,dac_ctrl,value,ddr]
  });Audio{_firmware:self,saved}
 }
}
pub struct Audio<'a>{_firmware:&'a mut Firmware,saved:[u8;6]}
impl Audio<'_>{pub fn sample(&mut self,value:u8)->Result<(),Error>{if value>63{return Err(Error::OutOfRange);}critical::with(|_|unsafe{let old=read(0xff20 as*const u8);write(0xff20 as*mut u8,(old&3)|(value<<2));});Ok(())}}
impl Drop for Audio<'_>{fn drop(&mut self){critical::with(|_|unsafe{
 write(0xff21 as*mut u8,self.saved[3]|4);write(0xff20 as*mut u8,self.saved[4]);
 write(0xff21 as*mut u8,self.saved[3]&!4);write(0xff20 as*mut u8,self.saved[5]);write(0xff21 as*mut u8,self.saved[3]);
 for (address,old) in [(0xff01,self.saved[0]),(0xff03,self.saved[1]),(0xff23,self.saved[2])]{let current=read(address as*const u8);write(address as*mut u8,(current&!8)|(old&8));}
});}}
