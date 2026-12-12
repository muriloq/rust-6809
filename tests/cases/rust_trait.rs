trait Value {fn value(&self)->u16;}
struct A(u16);impl Value for A {fn value(&self)->u16 {self.0.wrapping_add(1)}}
#[inline(never)] fn invoke(x:&dyn Value)->u16 {x.value()}
pub fn run(a:u16,_:u16,_:u16)->u32 {invoke(&A(a)) as u32}
