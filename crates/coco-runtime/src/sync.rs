//! Arc plus a bounded release queue for IRQ/FIRQ users. Allocation and final
//! destruction belong to main code; ordinary Arc alone does not enforce that.
pub use portable_atomic_util::{Arc,Weak};
use core::{cell::UnsafeCell,mem::ManuallyDrop,ops::Deref};
#[derive(Clone,Copy)]struct Slot{state:u8,ptr:*const (),release:unsafe fn(*const ())}
unsafe fn empty_release(_: *const ()){}
impl Slot{const EMPTY:Self=Self{state:0,ptr:core::ptr::null(),release:empty_release};}
/// Each handle reserves a slot before it can enter an interrupt. Dropping it
/// only publishes that slot, so release never allocates or overflows a queue.

#[doc = "PT: Interface pública `DeferredDrops`; consulte o contrato do módulo e a referência bilíngue.\n\nEN: Public interface `DeferredDrops`; see the module contract and bilingual reference."]
pub struct DeferredDrops<const N:usize>{slots:UnsafeCell<[Slot;N]>}
// All slot accesses are protected by the platform-wide critical section.
// Stored releases originate only from Arc<T> where T: Send + Sync + 'static.
unsafe impl<const N:usize> Sync for DeferredDrops<N>{}
impl<const N:usize> Default for DeferredDrops<N>{fn default()->Self{Self::new()}}
impl<const N:usize> DeferredDrops<N>{

#[doc = "PT: Constrói o valor; consulte as validações e os efeitos de inicialização no contrato do tipo.\n\nEN: Construct the value; see the type contract for validation and initialization effects."]
pub const fn new()->Self{Self{slots:UnsafeCell::new([Slot::EMPTY;N])}}
 fn reserve(&self)->Option<usize>{critical_section::with(|_|{let slots=unsafe{&mut*self.slots.get()};for(i,s)in slots.iter_mut().enumerate(){if s.state==0{s.state=1;return Some(i);}}None})}

#[doc = "PT: Operação `available`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `available`; arguments and return follow the signature under the type contract in the library guide."]
pub fn available(&self)->usize{critical_section::with(|_|unsafe{&*self.slots.get()}.iter().filter(|s|s.state==0).count())}
 /// This transfers an existing strong reference; it does not allocate. If
 /// full, the original Arc is returned without changing its strong count.

#[doc = "PT: Operação `try_wrap`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `try_wrap`; arguments and return follow the signature under the type contract in the library guide."]
pub fn try_wrap<T:Send+Sync+'static>(&'static self,arc:Arc<T>)->Result<DeferredArc<T,N>,Arc<T>>{
  match self.reserve(){Some(slot)=>Ok(DeferredArc{arc:ManuallyDrop::new(arc),queue:self,slot}),None=>Err(arc)}
 }
 /// Release at most limit queued references, outside the critical section.
 /// # Safety
 /// Call only from main context, where allocation, deallocation and arbitrary
 /// T destructors are permitted. Never call from IRQ/FIRQ/NMI/signal handlers.

#[doc = "PT: Operação `drain`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `drain`; arguments and return follow the signature under the type contract in the library guide."]
pub unsafe fn drain(&self,limit:usize)->usize{
  let mut count=0;while count<limit{
   let item=critical_section::with(|_|{let slots=unsafe{&mut*self.slots.get()};for s in slots{if s.state==2{let item=*s;*s=Slot::EMPTY;return Some(item);}}None});
   match item{Some(s)=>{unsafe{(s.release)(s.ptr)};count+=1;},None=>break}
  }count
 }
}
/// Clone with try_clone before or during IRQ/FIRQ. Every handle holds a queue
/// reservation. Its Drop defers the reference decrement and any destructor.

#[doc = "PT: Interface pública `DeferredArc`; consulte o contrato do módulo e a referência bilíngue.\n\nEN: Public interface `DeferredArc`; see the module contract and bilingual reference."]
pub struct DeferredArc<T:Send+Sync+'static,const N:usize>{arc:ManuallyDrop<Arc<T>>,queue:&'static DeferredDrops<N>,slot:usize}
impl<T:Send+Sync+'static,const N:usize> DeferredArc<T,N>{

#[doc = "PT: Operação `try_clone`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `try_clone`; arguments and return follow the signature under the type contract in the library guide."]
pub fn try_clone(&self)->Option<Self>{let slot=self.queue.reserve()?;Some(Self{arc:ManuallyDrop::new(Arc::clone(&self.arc)),queue:self.queue,slot})}

#[doc = "PT: Operação `strong_count`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `strong_count`; arguments and return follow the signature under the type contract in the library guide."]
pub fn strong_count(&self)->usize{Arc::strong_count(&self.arc)}
}
impl<T:Send+Sync+'static,const N:usize> Deref for DeferredArc<T,N>{type Target=T;fn deref(&self)->&T{&self.arc}}
unsafe fn release<T>(ptr:*const ()){drop(unsafe{Arc::<T>::from_raw(ptr.cast())});}
impl<T:Send+Sync+'static,const N:usize> Drop for DeferredArc<T,N>{fn drop(&mut self){
 let ptr=Arc::into_raw(unsafe{ManuallyDrop::take(&mut self.arc)}).cast();
 critical_section::with(|_|{(unsafe{&mut*self.queue.slots.get()})[self.slot]=Slot{state:2,ptr,release:release::<T>};});
}}
#[cfg(test)]mod tests{
 use super::*;extern crate std;
 use std::{boxed::Box,sync::atomic::{AtomicUsize,Ordering},vec::Vec};
 struct Probe(Arc<AtomicUsize>);impl Drop for Probe{fn drop(&mut self){self.0.fetch_add(1,Ordering::SeqCst);}}
 #[test]fn reserve_before_irq_and_release_in_main(){
  let q=Box::leak(Box::new(DeferredDrops::<2>::new()));let count=Arc::new(AtomicUsize::new(0));let arc=Arc::new(Probe(count.clone()));let weak=Arc::downgrade(&arc);
  let p=q.try_wrap(arc).ok().unwrap();let r=p.try_clone().unwrap();assert!(p.try_clone().is_none());
  let extra=Arc::new(1);let extra=q.try_wrap(extra).err().unwrap();assert_eq!(Arc::strong_count(&extra),1);
  drop(p);drop(r);assert_eq!(count.load(Ordering::Relaxed),0);assert!(weak.upgrade().is_some());
  assert_eq!(unsafe{q.drain(0)},0);assert_eq!(unsafe{q.drain(1)},1);assert_eq!(count.load(Ordering::Relaxed),0);
  assert_eq!(unsafe{q.drain(1)},1);assert_eq!(count.load(Ordering::Relaxed),1);assert!(weak.upgrade().is_none());assert_eq!(q.available(),2);assert_eq!(unsafe{q.drain(9)},0);
 }
 #[test]fn concurrent_producers_do_not_lose_releases(){
  let q:&'static DeferredDrops<64>=Box::leak(Box::new(DeferredDrops::new()));let count=Arc::new(AtomicUsize::new(0));let p=q.try_wrap(Arc::new(Probe(count.clone()))).ok().unwrap();let mut threads=Vec::new();
  for _ in 0..32{let handle=p.try_clone().unwrap();threads.push(std::thread::spawn(move||drop(handle)));}
  for t in threads{t.join().unwrap();}drop(p);assert_eq!(count.load(Ordering::Relaxed),0);assert_eq!(unsafe{q.drain(64)},33);assert_eq!(count.load(Ordering::Relaxed),1);assert_eq!(q.available(),64);
 }
 #[test]fn zero_capacity_returns_ownership(){let q=Box::leak(Box::new(DeferredDrops::<0>::new()));let p=q.try_wrap(Arc::new(7)).err().unwrap();assert_eq!(*p,7);assert_eq!(unsafe{q.drain(1)},0);}
}
