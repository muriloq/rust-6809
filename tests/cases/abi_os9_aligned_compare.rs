#[repr(align(16))]struct Frame([u16;144]);
#[inline(never)]
fn compare(expected:*const u16,slot:&*const u16,witness:u16)->bool{
 let mut frame=Frame([0;144]);
 unsafe{core::ptr::write_volatile(frame.0.as_mut_ptr(),witness);}
 expected==*slot
}
pub fn run(a:u16,b:u16,c:u16)->u32{
 let values=[a,b,c,a^b];let expected=unsafe{values.as_ptr().add((a&3)as usize)};let actual=unsafe{values.as_ptr().add((b&3)as usize)};
 compare(expected,&actual,c)as u32
}
