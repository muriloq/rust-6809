pub fn run(a:u16,b:u16,c:u16)->u32 { let mut x=[a,b,77]; x[(c%3) as usize]=99; x[0] as u32+2*x[1] as u32+3*x[2] as u32 }
