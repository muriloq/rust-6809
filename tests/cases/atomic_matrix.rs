use coco_runtime::atomic::*;
use Ordering::*;
pub fn run(a:u16,b:u16,_:u16)->u32{
 let mut byte=AtomicU8::new(a as u8);*byte.get_mut()=b as u8;
 if byte.fetch_and(0x55,SeqCst)!=b as u8||byte.fetch_or(0xaa,SeqCst)!=(b as u8&0x55){return 2;}
 if byte.fetch_xor(0xff,SeqCst)!=((b as u8&0x55)|0xaa){return 3;}
 let signed=AtomicI16::new(a as i16);let expected=(a as i16).wrapping_sub(b as i16);
 if signed.fetch_sub(b as i16,AcqRel)!=a as i16||signed.load(Acquire)!=expected{return 4;}
 signed.fetch_min(-1,SeqCst);if signed.load(Relaxed)!=expected.min(-1){return 5;}
 signed.fetch_max(1,SeqCst);if signed.load(Relaxed)!=1{return 6;}
 let flag=AtomicBool::new(false);if flag.swap(true,Acquire)||!flag.fetch_and(false,Release)||flag.load(Relaxed){return 7;}
 let(mut first,mut second)=(a,b);let p=&mut first as*mut u16;let q=&mut second as*mut u16;let pointer=AtomicPtr::new(p);
 if pointer.compare_exchange(p,q,SeqCst,Relaxed)!=Ok(p)||pointer.load(Acquire)!=q||unsafe{*pointer.load(Relaxed)}!=b{return 8;}
 let word=AtomicUsize::new(usize::MAX);if word.fetch_add(1,SeqCst)!=usize::MAX||word.load(Relaxed)!=0{return 9;}
 fence(SeqCst);compiler_fence(SeqCst);1
}
