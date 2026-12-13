#[repr(C)] pub struct Tail { data:[u8;5] }
#[repr(C)] pub struct A1 {data:[u8;1]}
#[unsafe(no_mangle)] #[inline(never)] pub extern "C" fn combinations_a1(mut a:A1,seed:u8)->A1 {
 for i in 0..1 {a.data[i]=a.data[i].wrapping_add(seed)^((i as u8).wrapping_mul(17));}
 a
}
#[repr(C)] pub struct A2 {data:[u8;2]}
#[unsafe(no_mangle)] #[inline(never)] pub extern "C" fn combinations_a2(mut a:A2,seed:u8)->A2 {
 for i in 0..2 {a.data[i]=a.data[i].wrapping_add(seed)^((i as u8).wrapping_mul(17));}
 a
}
#[repr(C)] pub struct A3 {data:[u8;3]}
#[unsafe(no_mangle)] #[inline(never)] pub extern "C" fn combinations_a3(mut a:A3,seed:u8)->A3 {
 for i in 0..3 {a.data[i]=a.data[i].wrapping_add(seed)^((i as u8).wrapping_mul(17));}
 a
}
#[repr(C)] pub struct A4 {data:[u8;4]}
#[unsafe(no_mangle)] #[inline(never)] pub extern "C" fn combinations_a4(mut a:A4,seed:u8)->A4 {
 for i in 0..4 {a.data[i]=a.data[i].wrapping_add(seed)^((i as u8).wrapping_mul(17));}
 a
}
#[repr(C)] pub struct A5 {data:[u8;5]}
#[unsafe(no_mangle)] #[inline(never)] pub extern "C" fn combinations_a5(mut a:A5,seed:u8)->A5 {
 for i in 0..5 {a.data[i]=a.data[i].wrapping_add(seed)^((i as u8).wrapping_mul(17));}
 a
}
#[repr(C)] pub struct A7 {data:[u8;7]}
#[unsafe(no_mangle)] #[inline(never)] pub extern "C" fn combinations_a7(mut a:A7,seed:u8)->A7 {
 for i in 0..7 {a.data[i]=a.data[i].wrapping_add(seed)^((i as u8).wrapping_mul(17));}
 a
}
#[repr(C)] pub struct A8 {data:[u8;8]}
#[unsafe(no_mangle)] #[inline(never)] pub extern "C" fn combinations_a8(mut a:A8,seed:u8)->A8 {
 for i in 0..8 {a.data[i]=a.data[i].wrapping_add(seed)^((i as u8).wrapping_mul(17));}
 a
}
#[repr(C)] pub struct A9 {head:[u8;4],tail:Tail}
#[unsafe(no_mangle)] #[inline(never)] pub extern "C" fn combinations_a9(mut a:A9,seed:u8)->A9 {
 for i in 0..4 {a.head[i]=a.head[i].wrapping_add(seed)^((i as u8).wrapping_mul(17));}
 for i in 0..5 {a.tail.data[i]=a.tail.data[i].wrapping_add(seed)^(((i+4) as u8).wrapping_mul(17));}
 a
}
unsafe extern "C" {fn combinations_aggregates(a:u16,b:u16,c:u16)->u32;}
pub fn run(a:u16,b:u16,c:u16)->u32 {unsafe {combinations_aggregates(a,b,c)}}
