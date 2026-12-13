//! The DECB port has no stack walker or runtime symbol resolver. This is an
//! explicit unsupported status, as allowed by the portable Backtrace API.
#[derive(Clone,Copy,Debug,Eq,PartialEq)]#[non_exhaustive]
pub enum BacktraceStatus{Unsupported,Disabled,Captured}
pub struct Backtrace{disabled:bool}
impl Backtrace{
 pub fn capture()->Self{Self{disabled:false}}
 pub fn force_capture()->Self{Self{disabled:false}}
 pub const fn disabled()->Self{Self{disabled:true}}
 pub fn status(&self)->BacktraceStatus{if self.disabled{BacktraceStatus::Disabled}else{BacktraceStatus::Unsupported}}
}
impl crate::fmt::Display for Backtrace{fn fmt(&self,f:&mut crate::fmt::Formatter<'_>)->crate::fmt::Result{f.write_str(if self.disabled{"disabled backtrace"}else{"unsupported backtrace"})}}
impl crate::fmt::Debug for Backtrace{fn fmt(&self,f:&mut crate::fmt::Formatter<'_>)->crate::fmt::Result{crate::fmt::Display::fmt(self,f)}}
