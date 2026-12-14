pub use core::panic::{AssertUnwindSafe,Location,PanicInfo,RefUnwindSafe,UnwindSafe,panic_2015,panic_2021};
// Single-process hooks; the std runtime must not be called from interrupts.
pub struct PanicHookInfo<'a>{info:Option<&'a PanicInfo<'a>>,location:&'a Location<'a>,payload:&'a(dyn core::any::Any+Send)}
impl<'a>PanicHookInfo<'a>{
 pub fn payload(&self)->&(dyn core::any::Any+Send){self.payload}
 pub fn payload_as_str(&self)->Option<&str>{self.payload.downcast_ref::<&str>().copied().or_else(||self.payload.downcast_ref::<String>().map(String::as_str))}
 pub fn location(&self)->Option<&Location<'_>>{Some(self.location)}
 pub fn can_unwind(&self)->bool{false}
}
impl crate::fmt::Display for PanicHookInfo<'_>{fn fmt(&self,f:&mut crate::fmt::Formatter<'_>)->crate::fmt::Result{if let Some(info)=self.info{info.fmt(f)}else{write!(f,"panicked at {}:\n{}",self.location,self.payload_as_str().unwrap_or("Box<dyn Any>"))}}}
type Hook=Box<dyn Fn(&PanicHookInfo<'_>)+Sync+Send+'static>;
struct State(core::cell::UnsafeCell<(bool,Option<Hook>)>);unsafe impl Sync for State{}
static STATE:State=State(core::cell::UnsafeCell::new((false,None)));
#[path="panic_output.rs"]mod output;
fn default_output(args:core::fmt::Arguments<'_>){output::report_to(&mut crate::io::stderr(),args);}
fn default_hook(h:&PanicHookInfo<'_>){default_output(format_args!("{}\n",h));}
pub fn set_hook(h:Hook){unsafe{if (*STATE.0.get()).0{coco_runtime::process::exit(101);}(*STATE.0.get()).1=Some(h);}}
pub fn take_hook()->Hook{unsafe{if (*STATE.0.get()).0{coco_runtime::process::exit(101);}(*STATE.0.get()).1.take().unwrap_or_else(||Box::new(default_hook))}}
pub fn panicking()->bool{unsafe{(*STATE.0.get()).0}}
fn begin(){unsafe{if (*STATE.0.get()).0{let _=crate::io::Write::write_all(&mut crate::io::stderr(),b"panic while reporting panic\n");coco_runtime::process::exit(101);}(*STATE.0.get()).0=true;}}
fn invoke(info:&PanicHookInfo<'_>){unsafe{if let Some(h)=(*STATE.0.get()).1.as_ref(){h(info);}else{default_hook(info);}}}
#[track_caller]pub fn panic_any<M:core::any::Any+Send>(message:M)->!{begin();invoke(&PanicHookInfo{info:None,location:Location::caller(),payload:&message});coco_runtime::process::exit(101)}
pub(crate) fn report(info:&PanicInfo<'_>)->! {
 begin();
 // The default hook needs no allocation, so panic reporting also works on OOM.
 if unsafe{(*STATE.0.get()).1.is_none()}{default_output(format_args!("{}\n",info));}
 else if let Some(text)=info.message().as_str(){invoke(&PanicHookInfo{info:Some(info),location:info.location().unwrap(),payload:&text});}
 else{let text=crate::format!("{}",info.message());invoke(&PanicHookInfo{info:Some(info),location:info.location().unwrap(),payload:&text});}
 coco_runtime::process::exit(101)
}
