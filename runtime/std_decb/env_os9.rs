//! OS-9 process arguments and data working directory. No invented environment
//! variables: the kernel has no Unix-style inherited name/value environment.
use crate::{ffi::{CStr,OsString},io,path::{Path,PathBuf}};
use core::iter::FusedIterator;
// Shared CRT capture is immutable after initialization.
pub(crate) unsafe fn init(argc:isize,argv:*const *const u8){if unsafe{coco_runtime::env::init_args(argc,argv)}.is_err(){panic!("invalid CRT arguments");}}
pub struct ArgsOs{inner:coco_runtime::env::Args}
impl core::fmt::Debug for ArgsOs{fn fmt(&self,f:&mut core::fmt::Formatter<'_>)->core::fmt::Result{f.debug_struct("ArgsOs").field("remaining",&self.len()).finish()}}
fn value(s:&CStr)->OsString{unsafe{OsString::from_encoded_bytes_unchecked(s.to_bytes().to_vec())}}
impl Iterator for ArgsOs{
 type Item=OsString;
 fn next(&mut self)->Option<OsString>{self.inner.next().map(value)}
 fn size_hint(&self)->(usize,Option<usize>){self.inner.size_hint()}
}
impl DoubleEndedIterator for ArgsOs{fn next_back(&mut self)->Option<OsString>{self.inner.next_back().map(value)}}
impl ExactSizeIterator for ArgsOs{}
impl FusedIterator for ArgsOs{}
pub fn args_os()->ArgsOs{ArgsOs{inner:match coco_runtime::env::args(){Ok(args)=>args,Err(_)=>panic!("CRT arguments not initialized")}}}
#[derive(Debug)]pub struct Args{inner:ArgsOs}
impl Iterator for Args{type Item=String;fn next(&mut self)->Option<String>{self.inner.next().map(|v|v.into_string().unwrap_or_else(|_|panic!("argument is not valid UTF-8")))}fn size_hint(&self)->(usize,Option<usize>){self.inner.size_hint()}}
impl DoubleEndedIterator for Args{fn next_back(&mut self)->Option<String>{self.inner.next_back().map(|v|v.into_string().unwrap_or_else(|_|panic!("argument is not valid UTF-8")))}}
impl ExactSizeIterator for Args{}
impl FusedIterator for Args{}
pub fn args()->Args{Args{inner:args_os()}}
pub fn current_dir()->io::Result<PathBuf>{crate::fs::current_dir()}
pub fn set_current_dir<P:AsRef<Path>>(path:P)->io::Result<()>{let name=crate::fs::native_path(path.as_ref())?;if unsafe{coco_runtime::platform::coco_std_chdir(name.as_ptr())}<0{Err(io::Error::last_os_error())}else{Ok(())}}
