//! Software atomics: IRQ/FIRQ exclusion on DECB, managed deferred signals on
//! OS-9. Never NMI, multiple Rust threads or process-shared memory.
//! core::sync::atomic and target_has_atomic remain unchanged. All accesses to
//! shared storage must use this API; do not mix atomic and non-atomic accesses.
pub use portable_atomic::{AtomicBool,AtomicU8,AtomicI8,AtomicU16,AtomicI16,AtomicU32,AtomicI32,AtomicU64,AtomicI64,AtomicUsize,AtomicIsize,AtomicPtr,Ordering,fence,compiler_fence};
#[cfg(all(target_arch="mc6809",target_os="decb"))]
mod provider{
 struct CoCo;
 critical_section::set_impl!(CoCo);
 unsafe impl critical_section::Impl for CoCo{
  unsafe fn acquire()->critical_section::RawRestoreState{
   unsafe extern "C"{fn coco_critical_enter()->u8;}
   let old=unsafe{coco_critical_enter()};core::sync::atomic::compiler_fence(core::sync::atomic::Ordering::SeqCst);old
  }
  unsafe fn release(old:critical_section::RawRestoreState){
   unsafe extern "C"{fn coco_critical_restore(old:u8);}
   core::sync::atomic::compiler_fence(core::sync::atomic::Ordering::SeqCst);unsafe{coco_critical_restore(old)};core::sync::atomic::compiler_fence(core::sync::atomic::Ordering::SeqCst);
  }
 }
}
#[cfg(all(target_arch="mc6809",target_os="os9"))]
mod os9_provider{
 struct OS9;
 critical_section::set_impl!(OS9);
 unsafe impl critical_section::Impl for OS9{
  unsafe fn acquire()->critical_section::RawRestoreState{
   unsafe extern "C"{fn coco_os9_atomic_enter()->u8;}
   let old=unsafe{coco_os9_atomic_enter()};
   if old&0x80!=0{panic!("OS-9 atomics require exclusive Signals::install before use");}
   core::sync::atomic::compiler_fence(core::sync::atomic::Ordering::SeqCst);old
  }
  unsafe fn release(old:critical_section::RawRestoreState){
   unsafe extern "C"{fn coco_os9_atomic_restore(old:u8);}
   core::sync::atomic::compiler_fence(core::sync::atomic::Ordering::SeqCst);unsafe{coco_os9_atomic_restore(old)};core::sync::atomic::compiler_fence(core::sync::atomic::Ordering::SeqCst);
  }
 }
}
#[cfg(test)]mod tests{
 use super::*;
 #[test]fn wrapping_cas_and_pointer(){let x=AtomicU16::new(65535);assert_eq!(x.fetch_add(1,Ordering::SeqCst),65535);assert_eq!(x.load(Ordering::Acquire),0);assert_eq!(x.compare_exchange(0,9,Ordering::AcqRel,Ordering::Acquire),Ok(0));assert_eq!(x.compare_exchange(0,1,Ordering::SeqCst,Ordering::Relaxed),Err(9));let p=AtomicPtr::<u16>::new(core::ptr::null_mut());assert!(p.load(Ordering::Relaxed).is_null());}
 #[test]#[should_panic]fn invalid_load_order(){let _=AtomicU16::new(0).load(Ordering::Release);}
 #[test]#[should_panic]fn invalid_store_order(){AtomicU16::new(0).store(1,Ordering::Acquire);} #[test]fn all_integer_width_boundaries(){
  macro_rules! check{($atomic:ident,$ty:ty)=>{{
   for value in [0 as $ty,1 as $ty,<$ty>::MIN,<$ty>::MAX,0x55 as $ty]{
    let x=$atomic::new(value);assert_eq!(x.fetch_add(1,Ordering::SeqCst),value);assert_eq!(x.load(Ordering::Acquire),value.wrapping_add(1));
    assert_eq!(x.fetch_sub(1,Ordering::AcqRel),value.wrapping_add(1));assert_eq!(x.swap(0,Ordering::Release),value);
    assert_eq!(x.compare_exchange(1,2,Ordering::SeqCst,Ordering::Acquire),Err(0));assert_eq!(x.compare_exchange(0,value,Ordering::Acquire,Ordering::Relaxed),Ok(0));assert_eq!(x.into_inner(),value);
   }
  }}}
  check!(AtomicU8,u8);check!(AtomicI8,i8);check!(AtomicU16,u16);check!(AtomicI16,i16);check!(AtomicU32,u32);check!(AtomicI32,i32);check!(AtomicU64,u64);check!(AtomicI64,i64);check!(AtomicUsize,usize);check!(AtomicIsize,isize);
 }

}
