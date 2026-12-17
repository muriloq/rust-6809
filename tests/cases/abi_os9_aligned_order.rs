#[repr(align(16))]struct Frame([u16;144]);
#[inline(never)]fn compare(left:*const u16,slot:&*const u16,witness:u16)->u32{
 let mut frame=Frame([0;144]);unsafe{core::ptr::write_volatile(frame.0.as_mut_ptr(),witness);}
 let right=*slot;
 (left==right)as u32|(((left!=right)as u32)<<1)|(((left<right)as u32)<<2)|(((left<=right)as u32)<<3)|(((left>right)as u32)<<4)|(((left>=right)as u32)<<5)
}
pub fn run(a:u16,b:u16,c:u16)->u32{
 let values=[a,b,c,a^b];let left=unsafe{values.as_ptr().add((a&3)as usize)};let right=unsafe{values.as_ptr().add((b&3)as usize)};compare(left,&right,c)
}
