//! Process-private OS-9 atomics with explicitly polled, coalescing signals.
//! No callback executes in the asynchronous F$Icpt intercept. The kernel may
//! preempt this process throughout: other processes cannot access these objects.
use core::marker::PhantomData;
unsafe extern "C"{
 fn coco_os9_signals_install()->u16;
 fn coco_os9_signal_take(index:u16)->u16;
 fn coco_os9_signal_send(packet:*const u8)->u16;
}
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
#[doc = "PT: Interface pública `Error`; consulte o contrato do módulo e a referência bilíngue.\n\nEN: Public interface `Error`; see the module contract and bilingual reference."]
pub enum Error{AlreadyInstalled,SectionActive,NotInitialized,Kernel(u8),InvalidSignal}
/// Exclusive owner of this process's intercept and callback dispatch policy.
/// Dropping this token does not unregister the process-lifetime intercept.
#[must_use]
#[doc = "PT: Interface pública `Signals`; consulte o contrato do módulo e a referência bilíngue.\n\nEN: Public interface `Signals`; see the module contract and bilingual reference."]
pub struct Signals{next:u16,_local:PhantomData<*mut ()>}
impl Signals{
 /// Install before the first atomic/Arc operation. Not needed for const static
 /// initialization. Signals 2..255 are deferred; 0/1 retain kernel semantics.
 /// # Safety
 /// Call from normal main context, owning F$Icpt exclusively for the rest of
 /// the process. No foreign intercept, signal handler or other process may
 /// access these atomics. All Rust callbacks must run through this dispatcher.
 /// There must be only one Rust execution context: no threads or a user-space
 /// scheduler switching Rust tasks while an exclusion section is active.
 /// Choose an explicit policy for termination signals 2..127; installation
 /// replaces their default termination behavior. Pending events of the same
 /// signal number coalesce. Keep polling, or deliberately accept deferral.

#[doc = "PT: Operação `install`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `install`; arguments and return follow the signature under the type contract in the library guide."]
pub unsafe fn install()->Result<Self,Error>{match unsafe{coco_os9_signals_install()}{0=>Ok(Self{next:2,_local:PhantomData}),0x100=>Err(Error::AlreadyInstalled),e=>Err(Error::Kernel(e as u8))}}
 /// Poll at most 254 flag bytes. Returns SectionActive without consuming
 /// events when called inside the provider's critical section. Round robin
 /// prevents a frequently delivered low signal number from starving others.

#[doc = "PT: Operação `poll`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `poll`; arguments and return follow the signature under the type contract in the library guide."]
pub fn poll(&mut self)->Result<Option<u8>,Error>{
  for _ in 0..254{let index=self.next;match unsafe{coco_os9_signal_take(index)}{
   0=>{},1=>{self.advance();return Ok(Some(index as u8));},0x100=>return Err(Error::SectionActive),0x101=>return Err(Error::NotInitialized),_=>return Err(Error::InvalidSignal)
  }self.advance();}Ok(None)
 }
 fn advance(&mut self){self.next=if self.next==255{2}else{self.next+1};}
 /// Execute at most budget callbacks in the calling main context. Callbacks
 /// may use atomics, Arc and the normal allocator; this is not an OS handler.

#[doc = "PT: Operação `dispatch`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `dispatch`; arguments and return follow the signature under the type contract in the library guide."]
pub fn dispatch(&mut self,budget:usize,mut callback:impl FnMut(u8))->Result<usize,Error>{let mut count=0;while count<budget{match self.poll()?{Some(signal)=>{callback(signal);count+=1;},None=>break}}Ok(count)}
 /// Exclude callback dispatch while performing a group of operations. This
 /// is process-local exclusion, not an OS scheduler or shared-memory lock.

#[doc = "PT: Operação `with_exclusion`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `with_exclusion`; arguments and return follow the signature under the type contract in the library guide."]
pub fn with_exclusion<R>(&mut self,body:impl FnOnce(&mut Self)->R)->R{critical_section::with(|_|body(self))}
}
/// Send a signal through F$Send. 0 kills, 1 wakes; those do not enter our
/// pending table. Kernel permissions and existing-pending errors propagate.

#[doc = "PT: Operação `send`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `send`; arguments and return follow the signature under the type contract in the library guide."]
pub fn send(pid:u8,signal:u8)->Result<(),Error>{let packet=[pid,signal];match unsafe{coco_os9_signal_send(packet.as_ptr())}{0=>Ok(()),e=>Err(Error::Kernel(e as u8))}}
