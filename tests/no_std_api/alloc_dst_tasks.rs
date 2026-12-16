extern crate alloc;
use alloc::{boxed::Box,rc::Rc,vec::Vec};
use core::{cell::Cell,future::Future,marker::PhantomPinned,pin::Pin,task::{Context,Poll,RawWaker,RawWakerVTable,Waker}};

#[cfg(target_arch="mc6809")]
#[global_allocator]
static HEAP:coco_runtime::arena::GlobalArena<512,32>=unsafe{coco_runtime::arena::GlobalArena::new()};

trait Fold { fn fold(&self,value:u16)->u16; }
struct Scale(u16);
impl Fold for Scale { fn fold(&self,value:u16)->u16{value.wrapping_mul(3).wrapping_add(self.0)} }

struct DropProbe<'a>(&'a Cell<u16>);
impl Drop for DropProbe<'_>{fn drop(&mut self){self.0.set(self.0.get()+1);}}

struct PinnedReady<'a>{value:u16,polled:bool,drops:&'a Cell<u16>,_pin:PhantomPinned}
impl Future for PinnedReady<'_>{
    type Output=u16;
    fn poll(self:Pin<&mut Self>,_:&mut Context<'_>)->Poll<u16>{
        let this=unsafe{self.get_unchecked_mut()};
        if this.polled{Poll::Pending}else{this.polled=true;Poll::Ready(this.value)}
    }
}
impl Drop for PinnedReady<'_>{fn drop(&mut self){self.drops.set(self.drops.get()+1);}}

unsafe fn clone_waker(_: *const())->RawWaker{raw_waker()}
unsafe fn no_op(_: *const()){}
static WAKER_VTABLE:RawWakerVTable=RawWakerVTable::new(clone_waker,no_op,no_op,no_op);
fn raw_waker()->RawWaker{RawWaker::new(core::ptr::null(),&WAKER_VTABLE)}

#[inline(never)]fn exercise(a:u16,b:u16,c:u16)->u32{
    let mut values=Vec::with_capacity(4);values.extend_from_slice(&[a,b,c,a^b]);
    let boxed_slice:Box<[u16]>=values.into_boxed_slice();
    let mut digest=0u32;for &value in boxed_slice.iter(){digest=digest.wrapping_mul(33).wrapping_add(value as u32);}

    let dynamic:Box<dyn Fold>=Box::new(Scale(a));
    let trait_result=dynamic.fold(c);

    let drops=Cell::new(0);
    let strong=Rc::new(DropProbe(&drops));let weak=Rc::downgrade(&strong);let second=strong.clone();
    if Rc::strong_count(&strong)!=2||Rc::weak_count(&strong)!=1{return 0xbad4d001;}
    drop(strong);drop(second);
    if weak.upgrade().is_some()||drops.get()!=1{return 0xbad4d002;}

    let ready=(a.rotate_left((c&15)as u32))^b;
    let mut future:Pin<Box<dyn Future<Output=u16>+'_>>=Box::pin(PinnedReady{value:ready,polled:false,drops:&drops,_pin:PhantomPinned});
    let waker=unsafe{Waker::from_raw(raw_waker())};let mut context=Context::from_waker(&waker);
    if Pin::as_mut(&mut future).poll(&mut context)!=Poll::Ready(ready){return 0xbad4d003;}
    drop(future);drop(weak);
    if drops.get()!=2{return 0xbad4d004;}

    drop(dynamic);drop(boxed_slice);
    #[cfg(target_arch="mc6809")]
    if unsafe{HEAP.used_bytes()}!=0{return 0xbad4d005;}
    digest^((trait_result as u32)<<16)^(ready as u32)^((drops.get()as u32)<<8)^1
}

pub fn run(a:u16,b:u16,c:u16)->u32{exercise(a,b,c)}
