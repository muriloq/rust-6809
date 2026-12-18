//! OS-9 CRT arguments and process data directory, without allocation.
use core::{ffi::CStr,iter::FusedIterator,marker::PhantomData};
use crate::{io::{self,Error,Result},platform::*};
/// Capture once before application code; repeated identical capture is allowed.
/// # Safety
/// argv and its argc non-null NUL-terminated strings must remain immutable and
/// live for the entire process. No signal/IRQ handler may initialize arguments.

#[doc = "PT: Operação `init_args`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `init_args`; arguments and return follow the signature under the type contract in the library guide."]
pub unsafe fn init_args(argc:isize,argv:*const *const u8)->Result<()>{io::native::count(unsafe{coco_runtime_capture_args(i16::try_from(argc).map_err(|_|Error::InvalidInput)?,argv)})?;Ok(())}
#[derive(Debug)]
#[doc = "PT: Interface pública `Args`; consulte o contrato do módulo e a referência bilíngue.\n\nEN: Public interface `Args`; see the module contract and bilingual reference."]
pub struct Args{front:usize,back:usize,_local:PhantomData<*mut ()>}
impl Iterator for Args{
 type Item=&'static CStr;
 fn next(&mut self)->Option<Self::Item>{if self.front==self.back{return None;}let i=self.front;self.front+=1;Some(value(i))}
 fn size_hint(&self)->(usize,Option<usize>){let n=self.back-self.front;(n,Some(n))}
}
fn value(index:usize)->&'static CStr{let p=unsafe{coco_runtime_arg(index as i16)};assert!(!p.is_null(),"invalid captured CRT argument");unsafe{CStr::from_ptr(p)}}
impl DoubleEndedIterator for Args{fn next_back(&mut self)->Option<Self::Item>{if self.front==self.back{None}else{self.back-=1;Some(value(self.back))}}}
impl ExactSizeIterator for Args{}
impl FusedIterator for Args{}

#[doc = "PT: Operação `args`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `args`; arguments and return follow the signature under the type contract in the library guide."]
pub fn args()->Result<Args>{let n=io::native::count(unsafe{coco_runtime_argc()})?;Ok(Args{front:0,back:n,_local:PhantomData})}

#[doc = "PT: Operação `current_dir`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `current_dir`; arguments and return follow the signature under the type contract in the library guide."]
pub fn current_dir(buffer:&mut[u8])->Result<&str>{
 if buffer.is_empty()||buffer.len()>32767{return Err(Error::InvalidInput);}
 io::native::count(unsafe{coco_std_getcwd(buffer.as_mut_ptr(),buffer.len()as u16)})?;
 let n=buffer.iter().position(|&b|b==0).ok_or(Error::InvalidInput)?;
 let path=core::str::from_utf8(&buffer[..n]).map_err(|_|Error::InvalidInput)?;
 if !path.starts_with('/'){return Err(Error::InvalidInput);}Ok(path)
}

#[doc = "PT: Operação `set_current_dir`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `set_current_dir`; arguments and return follow the signature under the type contract in the library guide."]
pub fn set_current_dir(path:&str)->Result<()>{let p=crate::fs::PathBuffer::new(path.as_bytes())?;io::native::count(unsafe{coco_std_chdir(p.as_ptr())})?;Ok(())}
