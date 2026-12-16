extern crate coco_runtime;
use api_verifier::btreemap_remove_entry_case;
#[cfg(target_arch="mc6809")]
#[global_allocator]
static HEAP:coco_runtime::arena::GlobalArena<512,32>=unsafe{coco_runtime::arena::GlobalArena::new()};
#[inline(never)]
fn exercise(a:u16,b:u16,c:u16)->u32{
 let result=btreemap_remove_entry_case(a,b,c);
 #[cfg(target_arch="mc6809")]
 if unsafe{HEAP.used_bytes()}!=0{return 0xbad4_7201;}
 result
}
pub fn run(a:u16,b:u16,c:u16)->u32{exercise(a,b,c)}
