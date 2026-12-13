//! Only language-entry termination. Process/environment services are excluded.
#[derive(Clone,Copy,Debug,Eq,PartialEq)]pub struct ExitCode(pub(crate)u8);
impl ExitCode {pub const SUCCESS:Self=Self(0);pub const FAILURE:Self=Self(1);}
impl From<u8> for ExitCode {fn from(v:u8)->Self{Self(v)}}
#[rustc_diagnostic_item="Termination"]pub trait Termination {fn report(self)->ExitCode;}
impl Termination for (){fn report(self)->ExitCode{ExitCode::SUCCESS}}
impl Termination for !{fn report(self)->ExitCode{self}}
impl Termination for ExitCode{fn report(self)->ExitCode{self}}
impl<T:Termination,E:crate::fmt::Debug> Termination for Result<T,E>{fn report(self)->ExitCode{match self{Ok(v)=>v.report(),Err(e)=>{let _=crate::io::Write::write_fmt(&mut crate::io::stderr(),format_args!("Error: {:?}\n",e));ExitCode::FAILURE}}}}
/// Terminate this EXEC invocation without running destructors; resume BASIC.
pub fn exit(code:i32)->!{coco_runtime::process::exit(code as u8)}
/// Disk BASIC has no signals. Abort terminates EXEC with status 101.
pub fn abort()->!{coco_runtime::process::exit(101)}
impl ExitCode{pub fn exit_process(self)->!{coco_runtime::process::exit(self.0)}}
