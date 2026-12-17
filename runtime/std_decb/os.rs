//! Disk BASIC platform extension traits. Unix and Windows extension APIs are absent.
mod byte_ffi {pub mod ffi {
 use crate::ffi::{OsStr,OsString};
 pub trait OsStrExt{fn as_bytes(&self)->&[u8];fn from_bytes(b:&[u8])->&Self;}
 impl OsStrExt for OsStr{fn as_bytes(&self)->&[u8]{self.as_encoded_bytes()}fn from_bytes(b:&[u8])->&Self{unsafe{OsStr::from_encoded_bytes_unchecked(b)}}}
 pub trait OsStringExt{fn from_vec(v:crate::vec::Vec<u8>)->Self;fn into_vec(self)->crate::vec::Vec<u8>;}
 impl OsStringExt for OsString{fn from_vec(v:crate::vec::Vec<u8>)->Self{unsafe{OsString::from_encoded_bytes_unchecked(v)}}fn into_vec(self)->crate::vec::Vec<u8>{self.into_encoded_bytes()}}
}}

#[cfg(target_os="decb")]pub mod decb {pub use super::byte_ffi::ffi;}
#[cfg(target_os="os9")]pub mod os9 {pub use super::byte_ffi::ffi;pub use coco_runtime::process::os9 as process;}
pub mod raw{pub use core::ffi::{c_char,c_schar,c_uchar,c_short,c_ushort,c_int,c_uint,c_long,c_ulong,c_longlong,c_ulonglong,c_float,c_double,c_void};}
#[path="fd.rs"]pub mod fd;
