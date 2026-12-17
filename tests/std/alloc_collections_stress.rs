#![feature(allocator_api)]
#[macro_use] mod support;
use std::alloc::{Allocator,System,Layout};

#[cfg(target_arch="mc6809")]
unsafe extern "C" { fn __coco_std_heap_reset(); fn __coco_std_heap_stats(out:*mut u16); }

fn main(){
    #[cfg(target_arch="mc6809")]
    unsafe { __coco_std_heap_reset(); }
    // Printable runtime bytes are transported by the ordinary std keyboard
    // adapter. The same six seeds execute this body on host and CoCo.
    let mut seeds=[0u8;6];for seed in &mut seeds{*seed=support::input();}
    for seed in seeds {
        let mut texts=Vec::with_capacity(3);
        for n in 0..3u8 { let mut s=String::with_capacity(8);s.push((b'A'+seed%26)as char);s.push((b'0'+n)as char);texts.push(s); }
        let ptr=texts.as_ptr();let cap=texts.capacity();let before=texts.clone();
        let failure=texts.try_reserve_exact(1024);
        if support::bounded_heap(){
            assert!(failure.is_err());assert_eq!(texts.as_ptr(),ptr);assert_eq!(texts.capacity(),cap);assert_eq!(texts,before);
        }
        for n in 0..3u8 {
            let content=texts[n as usize].clone();
            let reserve=texts[n as usize].try_reserve_exact(1024);
            if support::bounded_heap(){assert!(reserve.is_err());assert_eq!(texts[n as usize],content);}
        }
        assert_eq!(texts.len(),3);assert_eq!(texts[0].as_bytes()[0],b'A'+seed%26);
        drop(texts);drop(before);
    }

    let layout=Layout::from_size_align(7,16).unwrap();
    let allocation=System.allocate(layout);
    if support::bounded_heap(){assert!(allocation.is_ok());}
    if let Ok(block)=allocation { unsafe{System.deallocate(block.cast(),layout);} }
    #[cfg(target_arch="mc6809")]
    unsafe {
        let mut stats=[0u16;5];__coco_std_heap_stats(stats.as_mut_ptr());
        assert_eq!(stats[0],512);assert_eq!(stats[1],0);
        assert!(stats[2]>0&&stats[2]<=stats[0]);
        assert!(stats[4]>=24);
    }
    support::done("alloc_collections_stress");
}
