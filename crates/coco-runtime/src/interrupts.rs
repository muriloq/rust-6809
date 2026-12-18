//! BASIC-compatible VSYNC IRQ and cartridge FIRQ ownership. External .S glue.
use core::marker::PhantomData;
use crate::basic::{Error,Firmware};
unsafe extern "C"{
 fn coco_vsync_install(callback:unsafe extern "C" fn())->u16;fn coco_vsync_stop();
 fn coco_firq_install(callback:unsafe extern "C" fn())->u16;fn coco_firq_stop();
}
#[derive(Clone,Copy)]enum Source{Vsync,Cartridge}
#[must_use="dropping the guard restores the vector and interrupt enable"]

#[doc = "PT: Interface pública `Guard`; consulte o contrato do módulo e a referência bilíngue.\n\nEN: Public interface `Guard`; see the module contract and bilingual reference."]
pub struct Guard{source:Source,_local:PhantomData<*mut ()>}
impl Firmware{
 /// # Safety
 /// Callback must use only interrupt-safe, bounded code, no allocation,
 /// firmware, OS calls or unwinding. Shared Rust state needs critical::Mutex.
 /// No foreign vector/control reconfiguration; stop before exiting the program.
 /// Enabled unowned PIA sources return UnsupportedSource.
 /// Installation inside critical::with returns Busy. Drop preserves an
 /// enclosing critical section; otherwise it restores the previous CPU mask.
 /// IRQ/FIRQ callbacks do not nest. NMI is outside this API's ownership.

#[doc = "PT: Operação `vsync`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `vsync`; arguments and return follow the signature under the type contract in the library guide."]
pub unsafe fn vsync(&mut self,callback:unsafe extern "C" fn())->Result<Guard,Error>{install(Source::Vsync,callback)}
 /// # Safety
 /// Same callback contract as vsync. Own PIA1 CB1/CART exclusively; no other
 /// FIRQ sources may be enabled. CART wiring must supply edges. This replaces
 /// BASIC's cartridge-restart service while active and restores it on drop.

#[doc = "PT: Operação `cartridge_firq`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `cartridge_firq`; arguments and return follow the signature under the type contract in the library guide."]
pub unsafe fn cartridge_firq(&mut self,callback:unsafe extern "C" fn())->Result<Guard,Error>{install(Source::Cartridge,callback)}
}
fn install(source:Source,callback:unsafe extern "C" fn())->Result<Guard,Error>{
 #[cfg(coco_all_ram)]
 {let _=(source,callback);return Err(Error::UnsupportedSource);}
 #[cfg(not(coco_all_ram))]
 {
 let status=unsafe{match source{Source::Vsync=>coco_vsync_install(callback),Source::Cartridge=>coco_firq_install(callback)}};
 match status{0=>Ok(Guard{source,_local:PhantomData}),1=>Err(Error::Busy),3=>Err(Error::UnsupportedSource),_=>Err(Error::NotInitialized)}
 }
}
impl Drop for Guard{fn drop(&mut self){unsafe{match self.source{Source::Vsync=>coco_vsync_stop(),Source::Cartridge=>coco_firq_stop()}}}}
