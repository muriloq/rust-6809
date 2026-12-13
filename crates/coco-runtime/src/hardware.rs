//! CoCo 1/2 text, keyboard matrix and six-bit DAC. Own the PIAs exclusively.
//! OS-9 programs must use OS services instead; this module is excluded there.
use core::ptr::{read_volatile,write_volatile};
pub struct Hardware(());
unsafe extern "C" {fn coco_irq_start();fn coco_irq_stop();}
impl Hardware {
 /// # Safety
 /// Requires the ROM/DECB CoCo memory map and exclusive ownership of display
 /// and both PIAs, including interrupt handlers and any firmware users.
 pub unsafe fn new()->Self {Self(())}
 /// # Safety
 /// ROM only, DP=$20, IRQ/FIRQ masked, no existing installed handler. Export
 /// `extern "C" fn coco_irq_callback()` with no unwinding or allocation.
 /// Link `runtime/irq.S` (`cargo_coco.py --irq`). FIRQ remains masked.
 pub unsafe fn start_vsync(&mut self){unsafe{coco_irq_start();}}
 /// # Safety
 /// A matching start_vsync must be active. Restores the vector and PIA controls;
 /// returns with IRQ/FIRQ masked. Does not restore a previous CC value.
 pub unsafe fn stop_vsync(&mut self){unsafe{coco_irq_stop();}}
 pub fn text_at(&mut self,row:u8,column:u8,text:&[u8])->Result<(),()> {
  if row>=16||column>=32||text.len()>32-column as usize{return Err(());}
  for (i,&byte) in text.iter().enumerate(){unsafe{write_volatile((0x400+row as usize*32+column as usize+i) as *mut u8,byte&0x3f);}}
  Ok(())
 }
 /// Configure the PIA DDRs and return seven active-high row bits per column.
 /// This is a matrix snapshot, not ASCII decoding or keyboard debouncing.
 pub fn keyboard_matrix(&mut self)->[u8;8] {unsafe{
  let ca=read(0xff01);let cb=read(0xff03);
  write(0xff01,ca&!4);write(0xff00,0);write(0xff01,ca|4);
  write(0xff03,cb&!4);write(0xff02,255);write(0xff03,cb|4);
  let old=read(0xff02);let mut rows=[0;8];
  for i in 0..8 {write(0xff02,!(1<<i));rows[i]=!read(0xff00)&0x7f;}
  write(0xff02,old);rows
 }}
 /// Select the DAC mux, configure its output bits, and enable audio routing.
 pub fn enable_dac(&mut self) {unsafe{
  let c=read(0xff21);write(0xff21,c&!4);let d=read(0xff20);write(0xff20,d|0xfc);write(0xff21,c|4);
  let a=read(0xff01);write(0xff01,(a&0xc7)|0x30);
  let b=read(0xff03);write(0xff03,(b&0xc7)|0x30);
  let gate=read(0xff23);write(0xff23,(gate&0xc7)|0x38);
 }}
 pub fn dac(&mut self,sample:u8)->Result<(),()> {
  if sample>63{return Err(());}
  unsafe {let old=read(0xff20);write(0xff20,(old&3)|(sample<<2));}Ok(())
 }
 pub fn disable_dac(&mut self) {unsafe{let c=read(0xff23);write(0xff23,(c&0xc7)|0x30);}}
}
unsafe fn read(address:usize)->u8 {unsafe{read_volatile(address as *const u8)}}
unsafe fn write(address:usize,value:u8){unsafe{write_volatile(address as *mut u8,value);}}
