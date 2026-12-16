extern crate alloc;
use alloc::vec::Vec;
use coco_runtime::{atomic::{AtomicU16,Ordering::*},sync::{Arc,DeferredArc,DeferredDrops}};

#[cfg(target_arch="mc6809")]
#[global_allocator]static HEAP:coco_runtime::arena::GlobalArena<512,32>=unsafe{coco_runtime::arena::GlobalArena::new()};
static RELEASES:DeferredDrops<2>=DeferredDrops::new();
static DROPS:AtomicU16=AtomicU16::new(0);
static EVENTS:AtomicU16=AtomicU16::new(0);

struct Probe(u16);
impl Drop for Probe{fn drop(&mut self){DROPS.fetch_add(1,SeqCst);}}

#[cfg(all(target_arch="mc6809",not(target_os="os9")))]
static SLOT:coco_runtime::critical::Mutex<core::cell::RefCell<Option<DeferredArc<Probe,2>>>>=
    coco_runtime::critical::Mutex::new(core::cell::RefCell::new(None));

#[cfg(all(target_arch="mc6809",not(target_os="os9")))]
unsafe extern "C" fn irq_or_firq(){
    let item=coco_runtime::critical::with(|cs|SLOT.borrow(cs).borrow_mut().take());
    // DeferredArc::drop only publishes a pre-reserved slot; destruction and
    // allocator activity are deferred until main context drains the queue.
    drop(item);EVENTS.fetch_add(1,SeqCst);
}

#[cfg(target_os="os9")]
fn dispatch(signals:&mut coco_runtime::os9_signals::Signals)->bool{
    use coco_runtime::os9_signals::{send,Error};
    let pid=coco_runtime::os9::process_id()as u8;let mut sent=true;
    signals.with_exclusion(|s|{
        for code in [128,129]{if send(pid,code).is_err(){sent=false;}coco_runtime::os9::sleep_ticks(1);}
        if s.dispatch(2,|_|{} )!=Err(Error::SectionActive){sent=false;}
    });
    sent&&signals.dispatch(2,|_|{EVENTS.fetch_add(1,SeqCst);})==Ok(2)&&signals.poll()==Ok(None)
}

#[cfg(all(target_arch="mc6809",not(target_os="os9")))]
fn dispatch()->bool{
    unsafe extern "C"{fn coco_test_pending_delay();fn coco_test_stack()->u16;fn coco_test_dp()->u16;}
    let claimed=unsafe{coco_runtime::basic::Firmware::claim()};
    let mut firmware=match claimed{Ok(value)=>value,Err(_)=>return false};
    let original=coco_runtime::critical::masks();
    let stack=unsafe{coco_test_stack()};let dp=unsafe{coco_test_dp()};
    let irq_result=unsafe{firmware.vsync(irq_or_firq)};
    let irq=match irq_result{Ok(value)=>value,Err(_)=>return false};
    let firq_result=unsafe{firmware.cartridge_firq(irq_or_firq)};
    let firq=match firq_result{Ok(value)=>value,Err(_)=>return false};
    coco_runtime::critical::with(|_|unsafe{coco_test_pending_delay();});
    let mut spins=0u32;while EVENTS.load(Acquire)<2&&spins<65536{spins+=1;}
    drop(firq);drop(irq);
    EVENTS.load(Acquire)==2&&coco_runtime::critical::masks()==original&&
        unsafe{coco_test_stack()}==stack&&unsafe{coco_test_dp()}==dp
}

#[cfg(not(target_arch="mc6809"))]
fn dispatch()->bool{EVENTS.fetch_add(1,SeqCst);EVENTS.fetch_add(1,SeqCst);true}

#[inline(never)]fn exercise(a:u16,b:u16,c:u16)->u32{
    #[cfg(target_os="os9")]
    let mut signals=match unsafe{coco_runtime::os9_signals::Signals::install()}{Ok(s)=>s,Err(_)=>return 0xbad5200a};
    DROPS.store(0,SeqCst);EVENTS.store(0,SeqCst);
    let mut queue=Vec::new();queue.extend([a,b,c,a^b]);
    let model=[a,b,c,a^b];
    let tag=a.wrapping_add(b)^c;
    let root=Arc::new(Probe(tag));let weak=Arc::downgrade(&root);
    let Ok(handle)=RELEASES.try_wrap(root)else{return 0xbad52001;};

    #[cfg(all(target_arch="mc6809",not(target_os="os9")))]
    coco_runtime::critical::with(|cs|*SLOT.borrow(cs).borrow_mut()=Some(handle));
    #[cfg(any(target_os="os9",not(target_arch="mc6809")))]
    let held:DeferredArc<Probe,2>=handle;

    #[cfg(target_arch="mc6809")]
    let heap_before=unsafe{HEAP.metrics()};
    #[cfg(target_os="os9")]
    let delivered=dispatch(&mut signals);
    #[cfg(not(target_os="os9"))]
    let delivered=dispatch();
    if !delivered{return 0xbad52002;}
    #[cfg(target_arch="mc6809")]
    if unsafe{HEAP.metrics()}!=heap_before{return 0xbad5200b;}
    if EVENTS.load(Acquire)!=2||DROPS.load(Acquire)!=0{return 0xbad52003;}
    #[cfg(any(target_os="os9",not(target_arch="mc6809")))]drop(held);
    let Some(shared)=weak.upgrade()else{return 0xbad52004;};
    if shared.0!=tag{return 0xbad52005;}drop(shared);

    // The VecDeque remains live across both IRQ/FIRQ or signal
    // events. Mutate only existing entries after delivery, so no event handler
    // or callback performs an allocation.
    let count=EVENTS.load(Acquire);
    for i in 0..4usize{let q=queue.get_mut(i).unwrap();*q=q.wrapping_add(count);}
    let mut digest=0u32;
    for i in 0..4usize{let q=queue[i];if q!=model[i].wrapping_add(count){return 0xbad52006;}digest=digest.wrapping_mul(33).wrapping_add(q as u32);}
    if unsafe{RELEASES.drain(0)}!=0||DROPS.load(Acquire)!=0{return 0xbad52007;}
    if unsafe{RELEASES.drain(2)}!=1||DROPS.load(Acquire)!=1||weak.upgrade().is_some(){return 0xbad52008;}
    drop(weak);drop(queue);
    #[cfg(target_arch="mc6809")]if unsafe{HEAP.used_bytes()}!=0{return 0xbad52009;}
    digest^tag as u32^0x0002_0001
}

pub fn run(a:u16,b:u16,c:u16)->u32{exercise(a,b,c)}
