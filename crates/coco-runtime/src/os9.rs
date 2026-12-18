//! Direct Level I/II OS-9 services. Link `runtime/os9_api.S`; no hardware access.
pub mod basic09;
unsafe extern "C" {fn coco_os9_pid()->u16;fn coco_os9_sleep(ticks:u16)->u16;fn coco_os9_time(out:*mut u8)->u16;}
pub fn process_id()->u16 {unsafe{coco_os9_pid()}}
/// Sleep at least one OS tick. Zero would wait indefinitely, so it is rejected.
pub fn sleep_ticks(ticks:u16)->Option<u16> {if ticks==0{None}else{Some(unsafe{coco_os9_sleep(ticks)})}}
/// Six OS bytes: year since 1900, month, day, hour, minute, second.
pub fn time()->Result<[u8;6],u16> {
 let mut bytes=[0xff;6];let status=unsafe{coco_os9_time(bytes.as_mut_ptr())};
 if status==0{Ok(bytes)}else{Err(status)}
}

unsafe extern "C" {fn coco_os9_ready(path:u16)->u16;fn coco_os9_joystick(packet:*mut u8)->u16;}
/// Nonblocking console readiness through I$GetStt/SS.Ready. Redirection to a
/// driver without SS.Ready returns its error; NotRdy alone maps to false.
/// This follows the service carry bit, including older Tandy drivers which
/// leave B zero on success. RBF may acknowledge the call without checking
/// readiness/EOF: use file Read rather than treating this as an EOF test.
pub fn input_ready(path:u8)->Result<bool,u16>{match unsafe{coco_os9_ready(path as u16)}{0=>Ok(false),1=>Ok(true),e=>Err(e&255)}}
#[derive(Clone,Copy,Debug,PartialEq,Eq)]pub enum JoystickSide{Right,Left}
#[derive(Clone,Copy,Debug,PartialEq,Eq)]pub struct Joystick{pub buttons:u8,pub x:u16,pub y:u16}
/// Query the console driver's SS.Joy service. Coordinate range and availability
/// belong to that driver (CoCo 3 VTIO supports low/high-resolution devices).
pub fn joystick(path:u8,side:JoystickSide)->Result<Joystick,u16>{
 let mut packet=[path,match side{JoystickSide::Right=>0,JoystickSide::Left=>1},0,0,0,0,0];
 let error=unsafe{coco_os9_joystick(packet.as_mut_ptr())};
 if error!=0{Err(error)}else{Ok(Joystick{buttons:packet[2],x:u16::from_be_bytes([packet[3],packet[4]]),y:u16::from_be_bytes([packet[5],packet[6]])})}
}
