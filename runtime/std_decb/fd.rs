//! Owned and borrowed native Disk BASIC descriptors. No Unix ABI is implied.
use crate::{fmt,io,marker::PhantomData};
pub type RawFd=i16;
unsafe extern "C"{fn coco_std_close(fd:RawFd)->i16;fn coco_std_dup(fd:RawFd)->i16;}
#[derive(Debug)]#[repr(transparent)]pub struct OwnedFd{fd:RawFd}
#[derive(Clone,Copy,Debug)]#[repr(transparent)]pub struct BorrowedFd<'a>{fd:RawFd,lifetime:PhantomData<&'a OwnedFd>}
pub trait AsRawFd{fn as_raw_fd(&self)->RawFd;}
pub trait IntoRawFd{fn into_raw_fd(self)->RawFd;}
pub trait FromRawFd{/// The caller must transfer sole ownership of a valid descriptor.
 unsafe fn from_raw_fd(fd:RawFd)->Self;}
pub trait AsFd{fn as_fd(&self)->BorrowedFd<'_>;}
impl OwnedFd{pub fn try_clone(&self)->io::Result<Self>{self.as_fd().try_clone_to_owned()}}
impl Drop for OwnedFd{fn drop(&mut self){unsafe{coco_std_close(self.fd);}}}
impl<'a> BorrowedFd<'a>{
 /// The descriptor must remain open for 'a; it is not closed by this value.
 pub const unsafe fn borrow_raw(fd:RawFd)->Self{assert!(fd>=0);Self{fd,lifetime:PhantomData}}
 pub fn try_clone_to_owned(&self)->io::Result<OwnedFd>{let fd=unsafe{coco_std_dup(self.fd)};if fd<0{Err(io::Error::last_os_error())}else{Ok(OwnedFd{fd})}}
}
impl AsRawFd for OwnedFd{fn as_raw_fd(&self)->RawFd{self.fd}}
impl AsRawFd for BorrowedFd<'_>{fn as_raw_fd(&self)->RawFd{self.fd}}
impl IntoRawFd for OwnedFd{fn into_raw_fd(self)->RawFd{let fd=self.fd;core::mem::forget(self);fd}}
impl FromRawFd for OwnedFd{unsafe fn from_raw_fd(fd:RawFd)->Self{assert!(fd>=0);Self{fd}}}
impl AsFd for OwnedFd{fn as_fd(&self)->BorrowedFd<'_>{unsafe{BorrowedFd::borrow_raw(self.fd)}}}
impl AsFd for BorrowedFd<'_>{fn as_fd(&self)->BorrowedFd<'_>{*self}}
impl<T:AsFd+?Sized>AsFd for &T{fn as_fd(&self)->BorrowedFd<'_>{(**self).as_fd()}}
impl<T:AsRawFd+?Sized>AsRawFd for &T{fn as_raw_fd(&self)->RawFd{(**self).as_raw_fd()}}
