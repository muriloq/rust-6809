//! Direct Level I/II OS-9 services. Link `runtime/os9_api.S`; no hardware access.
unsafe extern "C" {fn coco_os9_pid()->u16;fn coco_os9_sleep(ticks:u16)->u16;fn coco_os9_time(out:*mut u8)->u16;}
pub fn process_id()->u16 {unsafe{coco_os9_pid()}}
/// Sleep at least one OS tick. Zero would wait indefinitely, so it is rejected.
pub fn sleep_ticks(ticks:u16)->Option<u16> {if ticks==0{None}else{Some(unsafe{coco_os9_sleep(ticks)})}}
/// Six OS bytes: year since 1900, month, day, hour, minute, second.
pub fn time()->Result<[u8;6],u16> {
 let mut bytes=[0xff;6];let status=unsafe{coco_os9_time(bytes.as_mut_ptr())};
 if status==0{Ok(bytes)}else{Err(status)}
}
