use core::{cell::Cell,mem::{MaybeUninit,ManuallyDrop,replace,swap}};
struct Value<'a>{value:u16,drops:&'a Cell<u16>}
impl Drop for Value<'_>{fn drop(&mut self){self.drops.set(self.drops.get()+1);}}
#[inline(never)]fn transfer(mut value:Value<'_>,seed:u16)->Value<'_>{value.value=value.value.wrapping_add(seed);value}
#[repr(align(16))]struct Frame([u16;16]);
#[inline(never)]fn exercise(a:u16,b:u16,c:u16)->u32{
 let drops=Cell::new(0);let mut frame=Frame([0;16]);unsafe{core::ptr::write_volatile(frame.0.as_mut_ptr(),c);}
 let mut manual=ManuallyDrop::new(Value{value:a,drops:&drops});
 let mut storage=MaybeUninit::uninit();storage.write(Value{value:b,drops:&drops});
 unsafe{storage.assume_init_mut().value^=a;}
 let mut value=transfer(unsafe{storage.assume_init_read()},c);
 let mut old=replace(&mut value,Value{value:c,drops:&drops});swap(&mut value,&mut old);
 let result=((manual.value as u32)<<16)|value.value as u32;let result=result^(old.value as u32);
 if drops.get()!=0{return 0xbad48001;}
 unsafe{ManuallyDrop::drop(&mut manual);}if drops.get()!=1{return 0xbad48002;}
 drop(value);drop(old);if drops.get()!=3{return 0xbad48003;}
 let mut last=MaybeUninit::uninit();last.write(Value{value:a^b,drops:&drops});unsafe{last.assume_init_drop();}
 if drops.get()!=4||unsafe{core::ptr::read_volatile(frame.0.as_ptr())}!=c{return 0xbad48004;}
 result^4
}
pub fn run(a:u16,b:u16,c:u16)->u32{exercise(a,b,c)}
