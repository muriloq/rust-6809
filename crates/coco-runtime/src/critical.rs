//! Single-CPU IRQ/FIRQ exclusion. NMI and OS-9 kernel interrupts are outside it.
use core::{cell::UnsafeCell,marker::PhantomData,sync::atomic::{compiler_fence,Ordering}};
unsafe extern "C"{fn coco_critical_enter()->u8;fn coco_critical_restore(cc:u8);fn coco_interrupt_masks()->u8;}
/// A non-Send/non-Sync proof, constructible only for the duration of `with`.
#[derive(Clone,Copy)]pub struct CriticalSection<'cs>{_scope:PhantomData<&'cs ()>,_local:PhantomData<*mut ()>}
struct Restore(u8);
impl Drop for Restore{fn drop(&mut self){compiler_fence(Ordering::SeqCst);unsafe{coco_critical_restore(self.0);}compiler_fence(Ordering::SeqCst);}}
/// Masks both IRQ/FIRQ, supports nesting and restores the previous CC state.
/// No protection against NMI. IRQ/FIRQ callbacks must obey the runtime contract.
/// Abort-on-panic does not return; this does not provide unwinding.
pub fn with<R>(f:impl for<'cs> FnOnce(CriticalSection<'cs>)->R)->R{
 let guard=Restore(unsafe{coco_critical_enter()});compiler_fence(Ordering::SeqCst);
 let value=f(CriticalSection{_scope:PhantomData,_local:PhantomData});drop(guard);value
}
pub fn masks()->u8{unsafe{coco_interrupt_masks()}}
/// Use Cell/RefCell inside this mutex. Never access it from NMI or foreign
/// handlers which bypass the IRQ/FIRQ mask discipline.
pub struct Mutex<T>{value:UnsafeCell<T>}
unsafe impl<T:Send> Sync for Mutex<T>{}
impl<T> Mutex<T>{
 pub const fn new(value:T)->Self{Self{value:UnsafeCell::new(value)}}
 pub fn borrow<'cs>(&'cs self,_:CriticalSection<'cs>)->&'cs T{unsafe{&*self.value.get()}}
}
