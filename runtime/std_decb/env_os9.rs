//! OS-9 process arguments and data working directory. No invented environment
//! variables: the kernel has no Unix-style inherited name/value environment.
use crate::{ffi::{CStr,OsString},io,path::{Path,PathBuf}};
use core::{iter::FusedIterator,marker::PhantomData};
static mut ARGC:usize=0;
static mut ARGV:*const *const u8=core::ptr::null();
// Called once by lang_start, before user code, with the pinned CRT's argv.
pub(crate) unsafe fn init(argc:isize,argv:*const *const u8){
 unsafe{ARGC=if argc>0&&!argv.is_null(){argc as usize}else{0};ARGV=argv;}
}
pub struct ArgsOs{front:usize,back:usize,_single_process:PhantomData<*mut ()>}
impl core::fmt::Debug for ArgsOs{fn fmt(&self,f:&mut core::fmt::Formatter<'_>)->core::fmt::Result{f.debug_struct("ArgsOs").field("remaining",&self.len()).finish()}}
fn value(index:usize)->OsString{
 // CRT owns the NUL-terminated strings for the lifetime of this process.
 let bytes=unsafe{CStr::from_ptr((*ARGV.add(index)).cast()).to_bytes()};
 unsafe{OsString::from_encoded_bytes_unchecked(bytes.to_vec())}
}
impl Iterator for ArgsOs{
 type Item=OsString;
 fn next(&mut self)->Option<OsString>{if self.front==self.back{return None;}let i=self.front;self.front+=1;Some(value(i))}
 fn size_hint(&self)->(usize,Option<usize>){let n=self.back-self.front;(n,Some(n))}
}
impl DoubleEndedIterator for ArgsOs{fn next_back(&mut self)->Option<OsString>{if self.front==self.back{None}else{self.back-=1;Some(value(self.back))}}}
impl ExactSizeIterator for ArgsOs{}
impl FusedIterator for ArgsOs{}
pub fn args_os()->ArgsOs{ArgsOs{front:0,back:unsafe{ARGC},_single_process:PhantomData}}
#[derive(Debug)]pub struct Args{inner:ArgsOs}
impl Iterator for Args{type Item=String;fn next(&mut self)->Option<String>{self.inner.next().map(|v|v.into_string().unwrap_or_else(|_|panic!("argument is not valid UTF-8")))}fn size_hint(&self)->(usize,Option<usize>){self.inner.size_hint()}}
impl DoubleEndedIterator for Args{fn next_back(&mut self)->Option<String>{self.inner.next_back().map(|v|v.into_string().unwrap_or_else(|_|panic!("argument is not valid UTF-8")))}}
impl ExactSizeIterator for Args{}
impl FusedIterator for Args{}
pub fn args()->Args{Args{inner:args_os()}}
pub fn current_dir()->io::Result<PathBuf>{crate::fs::current_dir()}
pub fn set_current_dir<P:AsRef<Path>>(path:P)->io::Result<()>{
 let name=crate::fs::native_path(path.as_ref())?;
 unsafe extern "C"{fn coco_std_chdir(path:*const u8)->i16;}
 if unsafe{coco_std_chdir(name.as_ptr().cast())}<0{Err(io::Error::last_os_error())}else{Ok(())}
}
