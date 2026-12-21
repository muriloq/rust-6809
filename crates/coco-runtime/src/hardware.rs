//! CoCo 1/2 text, keyboard matrix and six-bit DAC. Own the PIAs exclusively.
//! OS-9 programs must use OS services instead; this module is excluded there.
use core::ptr::{read_volatile,write_volatile};
use crate::critical;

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
 /// Snapshot the seven active-high row bits for each keyboard column.
 pub fn keyboard_matrix(&mut self)->[u8;8] {
  let mut rows=[0;8];
  // SAFETY: Hardware exclusively owns both PIA ports.
  unsafe { scan_keyboard(|column,pressed| { rows[column as usize]=pressed; false }); }
  rows
 }

 /// Borrow the DAC and analog multiplexer until the returned guard is dropped.
 pub fn audio(&mut self)->Dac<'_> {
  Dac { state: DacState::acquire(), _owner:self }
 }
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
/// Scoped six-bit DAC access while this guard borrows the hardware.
pub struct Dac<'a> {
    state: DacState,
    _owner: &'a mut Hardware,
}
impl Dac<'_> {
    pub fn sample(&mut self, sample: u8) -> Result<(), ()> { self.state.sample(sample) }
}

pub(crate) struct DacState([u8;6]);
impl DacState {
    pub(crate) fn acquire() -> Self {
        Self(critical::with(|_| unsafe {
            let a=read(0xff01); let b=read(0xff03);
            let gate=read(0xff23); let control=read(0xff21);
            write(0xff21,control|4);
            let value=read(0xff20);
            write(0xff21,control&!4);
            let direction=read(0xff20);
            write(0xff20,direction|0xfc);
            write(0xff21,control|4);
            write(0xff01,(a&0xc7)|0x30);
            write(0xff03,(b&0xc7)|0x30);
            write(0xff23,(gate&0xc7)|0x38);
            [a,b,gate,control,value,direction]
        }))
    }

    pub(crate) fn sample(&mut self, sample:u8)->Result<(),()> {
        if sample>63{return Err(());}
        critical::with(|_|unsafe{write(0xff20,(read(0xff20)&3)|(sample<<2));});
        Ok(())
    }
}
impl Drop for DacState {
    fn drop(&mut self) {
        let [a,b,gate,control,value,direction]=self.0;
        critical::with(|_| unsafe {
            write(0xff21,control&!4);write(0xff20,direction);
            write(0xff21,control|4);write(0xff20,value);
            write(0xff21,control&0x3f);
            for (address,saved) in [(0xff01,a),(0xff03,b),(0xff23,gate)] {
                write(address,(read(address)&7)|(saved&0x38));
            }
        });
    }
}

/// Visit active-high keyboard rows, starting with Shift's column 7.
/// Return true from the visitor to stop. Port settings are restored on
/// return. Reading the PIA data registers acknowledges their interrupts.
///
/// # Safety
/// The caller must own both PIA0 keyboard ports and their interrupt flags.
/// The visitor must not access those ports or call keyboard firmware.
pub unsafe fn scan_keyboard(mut visit: impl FnMut(u8,u8)->bool) {
    critical::with(|_| unsafe {
        let ca=read(0xff01)&0x3f;
        let cb=read(0xff03)&0x3f;
        write(0xff03,cb|4);
        let latch=read(0xff02);
        write(0xff03,cb&!4);
        let ddrb=read(0xff02);
        write(0xff02,0);

        write(0xff01,ca&!4);
        let ddra=read(0xff00);
        write(0xff00,ddra&0x80);
        write(0xff01,ca|4);
        write(0xff03,cb|4);
        write(0xff02,0);
        write(0xff03,cb&!4);

        for column in [7,0,1,2,3,4,5,6] {
            write(0xff02,1<<column);
            let _=read(0xff03);
            let _=read(0xff03);
            if visit(column,!read(0xff00)&0x7f) { break; }
        }

        write(0xff02,0);
        write(0xff03,cb|4);
        write(0xff02,latch);
        write(0xff01,ca&!4);
        write(0xff00,ddra);
        write(0xff01,ca);
        write(0xff03,cb&!4);
        write(0xff02,ddrb);
        write(0xff03,cb);
    });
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
