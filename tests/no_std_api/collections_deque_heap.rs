extern crate alloc;
use alloc::collections::{VecDeque,BinaryHeap};
#[cfg(target_arch="mc6809")]
#[global_allocator]static HEAP:coco_runtime::arena::GlobalArena<256,16>=unsafe{coco_runtime::arena::GlobalArena::new()};
#[inline(never)]fn exercise(a:u16,b:u16,c:u16)->u32{
 let mut queue=VecDeque::new();if queue.try_reserve_exact(8).is_err(){return 0xbad43001;}
 let mut model=[0u16;8];for i in 0..8{model[i]=a.wrapping_add(i as u16*17)^b;queue.push_back(model[i]);}
 for i in 0..3{if queue.pop_front()!=Some(model[i]){return 0xbad43002;}}
 for i in 0..5{model[i]=model[i+3];}
 for i in 0..3{let value=b.wrapping_add(i as u16)^c;queue.push_back(value);model[5+i]=value;}
 let(first,second)=queue.as_slices();if second.is_empty(){return 0xbad43003;}
 for i in 0..8{let value=if i<first.len(){first[i]}else{second[i-first.len()]};if value!=model[i]{return 0xbad43004;}}
 if queue.pop_back()!=Some(model[7]){return 0xbad43005;}queue.push_front(c);for i in (1..8).rev(){model[i]=model[i-1];}model[0]=c;
 let slice=queue.make_contiguous();for i in 0..8{if slice[i]!=model[i]{return 0xbad43006;}slice[i]^=b;model[i]^=b;}
 let mut heap=BinaryHeap::new();for value in queue{heap.push(value);}
 let mut maximum=0usize;for i in 1..8{if model[i]>model[maximum]{maximum=i;}}
 if heap.peek().copied()!=Some(model[maximum]){return 0xbad43007;}
 {let mut top=heap.peek_mut().unwrap();*top=top.wrapping_add(a^c);}model[maximum]=model[maximum].wrapping_add(a^c);
 for i in 1..8{let mut j=i;while j>0&&model[j-1]>model[j]{model.swap(j-1,j);j-=1;}}
 let mut digest=0u32;for i in(0..8).rev(){let value=heap.pop();if value!=Some(model[i]){return 0xbad43008;}digest=digest.wrapping_mul(33).wrapping_add(value.unwrap()as u32);}
 if !heap.is_empty()||heap.pop().is_some(){return 0xbad43009;}digest
}
pub fn run(a:u16,b:u16,c:u16)->u32{let value=exercise(a,b,c);
 #[cfg(target_arch="mc6809")]if unsafe{HEAP.used_bytes()}!=0{return 0xbad4300a;}
 value
}
