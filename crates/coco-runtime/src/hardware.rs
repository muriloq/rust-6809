//! CoCo 1/2 text, keyboard matrix and six-bit DAC. Own the PIAs exclusively.
//! OS-9 programs must use OS services instead; this module is excluded there.
use core::ptr::{read_volatile,write_volatile};

#[doc = "PT: Interface pública `Hardware`; consulte o contrato do módulo e a referência bilíngue.\n\nEN: Public interface `Hardware`; see the module contract and bilingual reference."]
pub struct Hardware(());
unsafe extern "C" {fn coco_irq_start();fn coco_irq_stop();}
impl Hardware {
 /// # Safety
 /// Requires the ROM/DECB CoCo memory map and exclusive ownership of display
 /// and both PIAs, including interrupt handlers and any firmware users.

#[doc = "PT: Constrói o valor; consulte as validações e os efeitos de inicialização no contrato do tipo.\n\nEN: Construct the value; see the type contract for validation and initialization effects."]
pub unsafe fn new()->Self {Self(())}
 /// # Safety
 /// ROM only, DP=$20, IRQ/FIRQ masked, no existing installed handler. Export
 /// `extern "C" fn coco_irq_callback()` with no unwinding or allocation.
 /// Link `runtime/irq.S` (`cargo_coco.py --irq`). FIRQ remains masked.

#[doc = "PT: Operação `start_vsync`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `start_vsync`; arguments and return follow the signature under the type contract in the library guide."]
pub unsafe fn start_vsync(&mut self){unsafe{coco_irq_start();}}
 /// # Safety
 /// A matching start_vsync must be active. Restores the vector and PIA controls;
 /// returns with IRQ/FIRQ masked. Does not restore a previous CC value.

#[doc = "PT: Operação `stop_vsync`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `stop_vsync`; arguments and return follow the signature under the type contract in the library guide."]
pub unsafe fn stop_vsync(&mut self){unsafe{coco_irq_stop();}}

#[doc = "PT: Operação `text_at`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `text_at`; arguments and return follow the signature under the type contract in the library guide."]
pub fn text_at(&mut self,row:u8,column:u8,text:&[u8])->Result<(),()> {
  if row>=16||column>=32||text.len()>32-column as usize{return Err(());}
  for (i,&byte) in text.iter().enumerate(){unsafe{write_volatile((0x400+row as usize*32+column as usize+i) as *mut u8,byte&0x3f);}}
  Ok(())
 }
 /// Configure the PIA DDRs and return seven active-high row bits per column.
 /// This is a matrix snapshot, not ASCII decoding or keyboard debouncing.

#[doc = "PT: Operação `keyboard_matrix`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `keyboard_matrix`; arguments and return follow the signature under the type contract in the library guide."]
pub fn keyboard_matrix(&mut self)->[u8;8] {unsafe{
  let ca=read(0xff01);let cb=read(0xff03);
  write(0xff01,ca&!4);write(0xff00,0);write(0xff01,ca|4);
  write(0xff03,cb&!4);write(0xff02,255);write(0xff03,cb|4);
  let old=read(0xff02);let mut rows=[0;8];
  for i in 0..8 {write(0xff02,!(1<<i));rows[i]=!read(0xff00)&0x7f;}
  write(0xff02,old);rows
 }}
 /// Select the DAC mux, configure its output bits, and enable audio routing.

#[doc = "PT: Operação `enable_dac`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `enable_dac`; arguments and return follow the signature under the type contract in the library guide."]
pub fn enable_dac(&mut self) {unsafe{
  let c=read(0xff21);write(0xff21,c&!4);let d=read(0xff20);write(0xff20,d|0xfc);write(0xff21,c|4);
  let a=read(0xff01);write(0xff01,(a&0xc7)|0x30);
  let b=read(0xff03);write(0xff03,(b&0xc7)|0x30);
  let gate=read(0xff23);write(0xff23,(gate&0xc7)|0x38);
 }}

#[doc = "PT: Operação `dac`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `dac`; arguments and return follow the signature under the type contract in the library guide."]
pub fn dac(&mut self,sample:u8)->Result<(),()> {
  if sample>63{return Err(());}
  unsafe {let old=read(0xff20);write(0xff20,(old&3)|(sample<<2));}Ok(())
 }

#[doc = "PT: Operação `disable_dac`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `disable_dac`; arguments and return follow the signature under the type contract in the library guide."]
pub fn disable_dac(&mut self) {unsafe{let c=read(0xff23);write(0xff23,(c&0xc7)|0x30);}}
}
unsafe fn read(address:usize)->u8 {unsafe{read_volatile(address as *const u8)}}
unsafe fn write(address:usize,value:u8){unsafe{write_volatile(address as *mut u8,value);}}


/// Wait for a new falling FS edge so a video page can be selected before
/// the next SAM reload. Restores the PIA control register on success or timeout.
///
/// # Safety
/// The caller must own PIA0 B and its FS interrupt source. IRQ and FIRQ must
/// stay masked while polling and through any hardware update at that edge.
pub unsafe fn wait_for_vsync() -> bool {
    unsafe {
        let control = read(0xff03);
        write(0xff03, (control & 0x3c) | 4);
        let _ = read(0xff02);
        let mut edge = false;
        for _ in 0..8192u16 {
            if read(0xff03) & 0x80 != 0 {
                edge = true;
                break;
            }
        }
        let _ = read(0xff02);
        write(0xff03, control & 0x3f);
        edge
    }
}
