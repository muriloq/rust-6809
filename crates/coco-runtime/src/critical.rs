//! Single-CPU IRQ/FIRQ exclusion. NMI and OS-9 kernel interrupts are outside it.
use core::{cell::UnsafeCell,marker::PhantomData,sync::atomic::{compiler_fence,Ordering}};
unsafe extern "C"{fn coco_critical_enter()->u8;fn coco_critical_restore(cc:u8);fn coco_interrupt_masks()->u8;}
/// A non-Send/non-Sync proof, constructible only for the duration of `with`.
#[derive(Clone,Copy)]
#[doc = "PT: Interface pública `CriticalSection`; consulte o contrato do módulo e a referência bilíngue.\n\nEN: Public interface `CriticalSection`; see the module contract and bilingual reference."]
pub struct CriticalSection<'cs>{_scope:PhantomData<&'cs ()>,_local:PhantomData<*mut ()>}
struct Restore(u8);
impl Drop for Restore{fn drop(&mut self){compiler_fence(Ordering::SeqCst);unsafe{coco_critical_restore(self.0);}compiler_fence(Ordering::SeqCst);}}
/// Masks both IRQ/FIRQ, supports nesting and restores the previous CC state.
/// No protection against NMI. IRQ/FIRQ callbacks must obey the runtime contract.
/// Abort-on-panic does not return; this does not provide unwinding.

#[doc = "PT: Operação `with`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `with`; arguments and return follow the signature under the type contract in the library guide."]
pub fn with<R>(f:impl for<'cs> FnOnce(CriticalSection<'cs>)->R)->R{
 let guard=Restore(unsafe{coco_critical_enter()});compiler_fence(Ordering::SeqCst);
 let value=f(CriticalSection{_scope:PhantomData,_local:PhantomData});drop(guard);value
}

#[doc = "PT: Operação `masks`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `masks`; arguments and return follow the signature under the type contract in the library guide."]
pub fn masks()->u8{unsafe{coco_interrupt_masks()}}
/// Use Cell/RefCell inside this mutex. Never access it from NMI or foreign
/// handlers which bypass the IRQ/FIRQ mask discipline.

#[doc = "PT: Interface pública `Mutex`; consulte o contrato do módulo e a referência bilíngue.\n\nEN: Public interface `Mutex`; see the module contract and bilingual reference."]
pub struct Mutex<T>{value:UnsafeCell<T>}
unsafe impl<T:Send> Sync for Mutex<T>{}
impl<T> Mutex<T>{

#[doc = "PT: Constrói o valor; consulte as validações e os efeitos de inicialização no contrato do tipo.\n\nEN: Construct the value; see the type contract for validation and initialization effects."]
pub const fn new(value:T)->Self{Self{value:UnsafeCell::new(value)}}

#[doc = "PT: Operação `borrow`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `borrow`; arguments and return follow the signature under the type contract in the library guide."]
pub fn borrow<'cs>(&'cs self,_:CriticalSection<'cs>)->&'cs T{unsafe{&*self.value.get()}}
}
