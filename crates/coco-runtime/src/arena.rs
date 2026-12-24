//! Reclaimable fixed-block arena. Caller supplies exclusive access, including ISRs.
use core::{alloc::Layout,ptr::NonNull};
use core::{alloc::GlobalAlloc,cell::UnsafeCell};
#[repr(align(16))]
struct Storage<const BYTES:usize>([u8;BYTES]);

#[doc = "PT: Interface pública `Arena`; consulte o contrato do módulo e a referência bilíngue.\n\nEN: Public interface `Arena`; see the module contract and bilingual reference."]
pub struct Arena<const BYTES:usize,const SLOTS:usize>{data:Storage<BYTES>,runs:[u16;SLOTS],used:usize,peak:usize,allocations:usize,failures:usize}
impl<const B:usize,const S:usize>Arena<B,S>{

#[doc = "PT: Constrói o valor; consulte as validações e os efeitos de inicialização no contrato do tipo.\n\nEN: Construct the value; see the type contract for validation and initialization effects."]
pub const fn new()->Self{Self{data:Storage([0;B]),runs:[0;S],used:0,peak:0,allocations:0,failures:0}}
 #[cfg_attr(target_os="os9",inline)]
 #[cfg_attr(not(target_os="os9"),inline(never))]

#[doc = "PT: Operação `allocate`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `allocate`; arguments and return follow the signature under the type contract in the library guide."]
pub fn allocate(&mut self,layout:Layout)->Option<NonNull<u8>>{
  if S==0||B%S!=0||B/S==0||S>=65535{return self.failed();}
  let block=B/S;let Some(rounded)=layout.size().max(1).checked_add(block-1) else{return self.failed();};let count=rounded/block;
  if count>S{return self.failed();}
  let base=self.data.0.as_mut_ptr();
  let mut start=0;
  while start<=S-count {
   // Layout alignment is a nonzero power of two; avoid a runtime divide.
   if (base as usize+start*block)&(layout.align()-1)==0 {
    let mut free=0;
    while free<count && self.runs[start+free]==0 {free+=1;}
    if free==count {
     self.runs[start]=count as u16;
     let mut i=start+1;while i<start+count {self.runs[i]=65535;i+=1;}
     self.used+=count*block;self.peak=self.peak.max(self.used);self.allocations=self.allocations.saturating_add(1);
     return NonNull::new(unsafe{base.add(start*block)});
    }
   }
   start+=1;
  }
  self.failed()
 }
 fn failed(&mut self)->Option<NonNull<u8>>{self.failures=self.failures.saturating_add(1);None}
 /// # Safety
 /// `pointer` must be a live allocation returned by this arena; never move the
 /// arena while allocations exist. All accesses to freed storage must cease.
 #[cfg_attr(target_os="os9",inline)]
 #[cfg_attr(not(target_os="os9"),inline(never))]

#[doc = "PT: Operação `deallocate`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `deallocate`; arguments and return follow the signature under the type contract in the library guide."]
pub unsafe fn deallocate(&mut self,pointer:NonNull<u8>){
  let index=(pointer.as_ptr() as usize-self.data.0.as_ptr() as usize)/(B/S);
  let count=self.runs[index] as usize;
  assert!(count>0&&count<65535&&index+count<=S);
  self.used-=count*(B/S);
  let mut i=index;while i<index+count {self.runs[i]=0;i+=1;}
 }
}
/// Global allocator for a single-threaded application whose IRQ handlers never allocate.

#[doc = "PT: Interface pública `GlobalArena`; consulte o contrato do módulo e a referência bilíngue.\n\nEN: Public interface `GlobalArena`; see the module contract and bilingual reference."]
pub struct GlobalArena<const BYTES:usize,const SLOTS:usize>{inner:UnsafeCell<Arena<BYTES,SLOTS>>}
unsafe impl<const B:usize,const S:usize>Sync for GlobalArena<B,S>{}
impl<const B:usize,const S:usize>GlobalArena<B,S>{
 /// # Safety
 /// Keep this object at a fixed address. All allocation/deallocation must be
 /// serialized: no threads, signal handlers, or IRQ handlers may allocate.

#[doc = "PT: Interface pública `unsafe`; consulte o contrato do módulo e a referência bilíngue.\n\nEN: Public interface `unsafe`; see the module contract and bilingual reference."]
pub const unsafe fn new()->Self{Self{inner:UnsafeCell::new(Arena::new())}}
 /// # Safety
 /// Exclude allocation/deallocation while inspecting metadata, including IRQs.

#[doc = "PT: Operação `used_bytes`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `used_bytes`; arguments and return follow the signature under the type contract in the library guide."]
pub unsafe fn used_bytes(&self)->usize {unsafe{(&*self.inner.get()).used}}
 /// # Safety
 /// Serialize access with every allocator operation, including IRQs.

#[doc = "PT: Operação `metrics`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `metrics`; arguments and return follow the signature under the type contract in the library guide."]
pub unsafe fn metrics(&self)->[usize;5]{let a=unsafe{&*self.inner.get()};[B,a.used,a.peak,a.allocations,a.failures]}
 /// # Safety
 /// Serialize access. Existing live allocations remain counted.

#[doc = "PT: Operação `reset_metrics`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `reset_metrics`; arguments and return follow the signature under the type contract in the library guide."]
pub unsafe fn reset_metrics(&self){let a=unsafe{&mut *self.inner.get()};a.peak=a.used;a.allocations=0;a.failures=0;}

#[doc = "PT: Operação `capacity`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `capacity`; arguments and return follow the signature under the type contract in the library guide."]
pub const fn capacity(&self)->usize {B}
}
unsafe impl<const B:usize,const S:usize>GlobalAlloc for GlobalArena<B,S>{
 #[inline(never)]
 unsafe fn alloc(&self,layout:Layout)->*mut u8{unsafe{(&mut *self.inner.get()).allocate(layout).map_or(core::ptr::null_mut(),|p|p.as_ptr())}}
 #[inline(never)]
 unsafe fn dealloc(&self,pointer:*mut u8,_:Layout){unsafe{(&mut *self.inner.get()).deallocate(NonNull::new_unchecked(pointer));}}
}
#[cfg(test)]mod tests{
 use super::*;
 #[test]fn reuse_and_exhaustion(){let mut a=Arena::<256,16>::new();let l=Layout::from_size_align(17,1).unwrap();
 let mut p=[NonNull::dangling();8];for v in &mut p{*v=a.allocate(l).unwrap();}
 assert!(a.allocate(l).is_none());unsafe{a.deallocate(p[3]);}assert_eq!(a.allocate(l),Some(p[3]));}
 #[test]fn global_usage_and_exhaustion(){let heap=unsafe{GlobalArena::<128,8>::new()};let layout=Layout::from_size_align(17,4).unwrap();unsafe{let p=GlobalAlloc::alloc(&heap,layout);assert!(!p.is_null());assert_eq!(heap.capacity(),128);assert_eq!(heap.used_bytes(),32);assert!(GlobalAlloc::alloc(&heap,Layout::from_size_align(256,1).unwrap()).is_null());GlobalAlloc::dealloc(&heap,p,layout);assert_eq!(heap.used_bytes(),0);}}
 #[test]fn metrics_include_rounding_failure_and_realloc_peak(){
 let heap=unsafe{GlobalArena::<128,8>::new()};unsafe{
 let l=Layout::from_size_align(17,1).unwrap();let p=heap.alloc(l);
 assert_eq!(heap.metrics(),[128,32,32,1,0]);
 let p=heap.realloc(p,l,33);assert!(!p.is_null());assert_eq!(heap.metrics(),[128,48,80,2,0]);
 assert!(heap.alloc(Layout::from_size_align(129,1).unwrap()).is_null());
 assert_eq!(heap.metrics(),[128,48,80,2,1]);heap.reset_metrics();assert_eq!(heap.metrics(),[128,48,48,0,0]);
 heap.dealloc(p,Layout::from_size_align(33,1).unwrap());assert_eq!(heap.metrics(),[128,0,48,0,0]);
 }}
 #[test]fn alignment_and_reclamation(){let mut a=Arena::<512,32>::new();for align in [1,2,4,8,16,32,64,128]{let l=Layout::from_size_align(33,align).unwrap();let p=a.allocate(l).unwrap();assert_eq!(p.as_ptr() as usize%align,0);unsafe{a.deallocate(p);}}}
}

#[cfg(test)]
mod speed_regressions {
 use super::*;
 #[test]
 fn fragmented_slots_still_honor_large_alignment_and_reclamation(){
  let mut arena=Arena::<1024,64>::new();
  let small=Layout::from_size_align(1,1).unwrap();
  let mut pointers=[NonNull::dangling();64];
  for p in &mut pointers{*p=arena.allocate(small).unwrap();}
  for i in (0..64).step_by(2){unsafe{arena.deallocate(pointers[i]);}}
  assert!(arena.allocate(Layout::from_size_align(32,32).unwrap()).is_none());
  for i in (1..64).step_by(2){unsafe{arena.deallocate(pointers[i]);}}
  for align in [16,32,64,128,256,512]{
   let p=arena.allocate(Layout::from_size_align(32,align).unwrap()).unwrap();
   assert_eq!(p.as_ptr()as usize%align,0);
   unsafe{arena.deallocate(p);}
  }
 }
}
