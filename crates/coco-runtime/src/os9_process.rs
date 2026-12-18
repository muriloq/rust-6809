//! Bounded OS-9 Fork/Wait ownership. No allocation or shell interpretation.
use core::ffi::CStr;
unsafe extern "C" {fn coco_os9_spawn(packet:*const u16)->u16;fn coco_os9_wait(result:*mut u8)->u16;}
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
#[doc = "PT: Interface pública `Error`; consulte o contrato do módulo e a referência bilíngue.\n\nEN: Public interface `Error`; see the module contract and bilingual reference."]
pub enum Error{Busy,InvalidInput,Kernel(u8),UnexpectedChild{expected:u8,actual:u8,status:u8}}
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
#[doc = "PT: Interface pública `ExitStatus`; consulte o contrato do módulo e a referência bilíngue.\n\nEN: Public interface `ExitStatus`; see the module contract and bilingual reference."]
pub struct ExitStatus{pub pid:u8,pub code:u8}
/// Owns the process-wide child queue. At most one child may be outstanding.
/// Dropping this token neither kills nor reaps children.
#[derive(Debug)]
#[doc = "PT: Interface pública `ProcessManager`; consulte o contrato do módulo e a referência bilíngue.\n\nEN: Public interface `ProcessManager`; see the module contract and bilingual reference."]
pub struct ProcessManager{pending:Option<u8>}
impl ProcessManager{
 /// # Safety
 /// This must be the only manager for the process, and no other code or signal
 /// handler may Fork or Wait while it exists. Do not claim it with live children.

#[doc = "PT: Adquire o recurso sob o contrato de exclusividade e estado inicial descrito no tipo.\n\nEN: Acquire the resource under the exclusivity and initial-state contract described by its type."]
pub unsafe fn claim()->Self{Self{pending:None}}
 /// Fork a program module with a CR-terminated parameter area (including CR).
 /// OS-9 copies the area before returning. Pages are additional 256-byte pages.

#[doc = "PT: Operação `spawn`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `spawn`; arguments and return follow the signature under the type contract in the library guide."]
pub fn spawn(&mut self,module:&CStr,parameters:&[u8],pages:u8)->Result<u8,Error>{
  if self.pending.is_some(){return Err(Error::Busy);}
  if module.to_bytes().is_empty()||module.to_bytes().iter().any(|&b|b<=32||b>=127)||parameters.last()!=Some(&13)||parameters.len()>32767{return Err(Error::InvalidInput);}
  let packet=[module.as_ptr()as u16,parameters.as_ptr()as u16,parameters.len()as u16,pages as u16];
  let result=unsafe{coco_os9_spawn(packet.as_ptr())};
  if result&0x100!=0{return Err(Error::Kernel(result as u8));}
  let pid=result as u8;self.pending=Some(pid);Ok(pid)
 }

#[doc = "PT: Operação `pending`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `pending`; arguments and return follow the signature under the type contract in the library guide."]
pub fn pending(&self)->Option<u8>{self.pending}

#[doc = "PT: Operação `wait`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `wait`; arguments and return follow the signature under the type contract in the library guide."]
pub fn wait(&mut self)->Result<ExitStatus,Error>{
  let expected=self.pending.ok_or(Error::InvalidInput)?;let mut bytes=[0;2];let error=unsafe{coco_os9_wait(bytes.as_mut_ptr())};
  if error!=0{return Err(Error::Kernel(error as u8));}
  if bytes[0]!=expected{return Err(Error::UnexpectedChild{expected,actual:bytes[0],status:bytes[1]});}
  self.pending=None;Ok(ExitStatus{pid:bytes[0],code:bytes[1]})
 }
}
