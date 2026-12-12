unsafe extern "C" {fn __rust6809_umulh64(a:u64,b:u64)->u64;}
pub fn run(a:u16,b:u16,c:u16)->u32 {
 let x=if a==0 {u64::MAX}else{((a as u64)<<48)|b as u64};
 let y=if c==0 {u64::MAX}else{((c as u64)<<48)|b as u64};
 let high=unsafe {__rust6809_umulh64(x as u64,y as u64)} as u64;
 (high as u32)^((high>>32) as u32)
}
