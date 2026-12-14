pub(crate) trait AsInner<T:?Sized>{fn as_inner(&self)->&T;}
pub(crate) trait FromInner<T>{fn from_inner(value:T)->Self;}
pub(crate) trait IntoInner<T>{fn into_inner(self)->T;}
pub mod os_str;
pub mod path;
pub mod io {
 pub fn errno()->crate::io::RawOsError{unsafe extern "C"{fn coco_service_errno()->i16;}unsafe{coco_service_errno() as _}}
 pub fn is_interrupted(code:crate::io::RawOsError)->bool{decode_error_kind(code)==crate::io::ErrorKind::Interrupted}
 pub fn decode_error_kind(code:crate::io::RawOsError)->crate::io::ErrorKind{
  use crate::io::ErrorKind::*;
  unsafe extern "C" {fn coco_std_error_kind(code:i16)->i16;}
  if code<i16::MIN as _||code>i16::MAX as _{return Other;}
  match unsafe{coco_std_error_kind(code as i16)}{1=>NotFound,2=>PermissionDenied,3=>AlreadyExists,4=>InvalidInput,5=>OutOfMemory,6=>StorageFull,7=>NotADirectory,8=>IsADirectory,9=>Unsupported,10=>BrokenPipe,11=>Interrupted,12=>WouldBlock,13=>ResourceBusy,14=>FileTooLarge,15=>NotSeekable,16=>CrossesDevices,17=>DirectoryNotEmpty,_=>Other}
 }
 pub fn format_error(code:crate::io::RawOsError,f:&mut crate::fmt::Formatter<'_>)->crate::fmt::Result {write!(f,"{} error {}",if cfg!(target_os="os9"){"OS-9"}else{"Disk BASIC"},code)}
}

pub mod cmath {pub use crate::math::*;}
