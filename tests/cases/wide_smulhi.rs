unsafe extern "C" {fn __rust6809_smulh64(a:i64,b:i64)->i64;}
pub fn run(a:u16,b:u16,c:u16)->u32 {
 let x=if a==0 {u64::MAX}else{((a as u64)<<48)|b as u64};
 let y=if c==0 {u64::MAX}else{((c as u64)<<48)|b as u64};
 let high=unsafe {__rust6809_smulh64(x as i64,y as i64)} as u64;
 (high as u32)^((high>>32) as u32)
}
