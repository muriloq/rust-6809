use coco_runtime::collections::Rc;
use core::cell::Cell;
#[cfg(target_arch="mc6809")]
#[global_allocator]
static HEAP:coco_runtime::arena::GlobalArena<512,32>=unsafe{coco_runtime::arena::GlobalArena::new()};
struct Probe<'a>{value:u16,count:&'a Cell<u16>}
impl Drop for Probe<'_>{fn drop(&mut self){self.count.set(self.count.get()+1);}}
#[inline(never)]
fn new_probe(value:u16,count:&Cell<u16>)->Rc<Probe<'_>>{Rc::new(Probe{value,count})}
pub fn run(a:u16,b:u16,_:u16)->u32{
 let count=Cell::new(0);
 for round in 0..32 {
  let p=new_probe(a.wrapping_add(round)^b,&count);let weak=Rc::downgrade(&p);let q=p.clone();
  if Rc::strong_count(&p)!=2||Rc::weak_count(&p)!=1{return 2;}
  drop(p);if q.value!=a.wrapping_add(round)^b||weak.upgrade().is_none(){return 3;}
  drop(q);if weak.upgrade().is_some()||count.get()!=round+1{return 4;}
 }
 1
}
