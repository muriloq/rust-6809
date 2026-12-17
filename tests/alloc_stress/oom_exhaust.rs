extern crate alloc;
use core::alloc::Layout;
#[inline(never)]fn exercise(a:u16,b:u16,c:u16)->u32{
 let layout=Layout::from_size_align(64,16).unwrap();let mut pointers=[core::ptr::null_mut();8];
 for i in 0..8{let p=unsafe{alloc::alloc::alloc(layout)};if p.is_null(){return 0xbad54001;}unsafe{core::ptr::write_volatile(&raw mut pointers[i],p);}
 for j in 0..64{unsafe{p.add(j).write((a as u8).wrapping_add(i as u8)^(b as u8).wrapping_add(j as u8));}}}
 let mut pointers=unsafe{core::ptr::read_volatile(&raw const pointers)};
 if api_verifier::stats()[1]!=512{return 0xbad54002;}
 let mut failed=core::ptr::null_mut();unsafe{core::ptr::write_volatile(&raw mut failed,alloc::alloc::alloc(layout));}let failed=unsafe{core::ptr::read_volatile(&raw const failed)};if !failed.is_null()||api_verifier::stats()[4]!=1{return 0xbad54003;}
 let mut digest=0u32;for i in 0..8{for j in 0..64{let actual=unsafe{pointers[i].add(j).read()};
 if actual!=((a as u8).wrapping_add(i as u8)^(b as u8).wrapping_add(j as u8)){return 0xbad54004;}
 digest=digest.wrapping_mul(33).wrapping_add(actual as u32);}}
 unsafe{alloc::alloc::dealloc(pointers[3],layout);}pointers[3]=core::ptr::null_mut();
 let small=Layout::from_size_align(32,32).unwrap();let p=unsafe{alloc::alloc::alloc(small)};
 if p.is_null()||p as usize%32!=0{return 0xbad54005;}unsafe{core::ptr::write_bytes(p,c as u8,32);alloc::alloc::dealloc(p,small);}
 for p in pointers{if !p.is_null(){unsafe{alloc::alloc::dealloc(p,layout);}}}
 let mut recovered=alloc::vec::Vec::new();if recovered.try_reserve_exact(16).is_err(){return 0xbad54006;}recovered.push(c);
 digest^recovered[0]as u32
}
pub fn run(a:u16,b:u16,c:u16)->u32{if !api_verifier::begin(){return 0xbad54f01;}let result=exercise(a,b,c);if !api_verifier::end(){return 0xbad54f02;}result}
