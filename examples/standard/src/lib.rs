#![no_std]
#![feature(alloc_error_handler)]
use coco_runtime::{collections::Vec,io::Read};
coco_runtime::application_runtime!(512,32);
#[unsafe(no_mangle)]
pub extern "C" fn coco_main()->u16 {
 let mut input=[0];if coco_runtime::io::stdin().read_exact(&mut input).is_err(){return 4;}
 coco_runtime::println!("OUT={}",input[0]);
 coco_runtime::eprintln!("ERR={}",input[0]);
 if input[0]==b'P'{panic!("requested {}",123u16);}
 let requested=if input[0]==b'M'{30000}else{8};
 let mut values=Vec::with_capacity(requested);values.push(input[0]);
 let value=unsafe{core::ptr::read_volatile(values.as_ptr())};
 coco_runtime::println!("VALUE={}",value);
 0
}
