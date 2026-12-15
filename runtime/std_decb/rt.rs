#[lang="start"]
pub fn lang_start<T:crate::process::Termination+'static>(main:fn()->T,_argc:isize,_argv:*const*const u8,_sigpipe:u8)->isize {
 #[cfg(target_os="os9")]unsafe{crate::env::init(_argc,_argv);}
 let code=main().report().0;
 unsafe extern "C" {fn coco_std_record_exit(code:i16);}
 unsafe{coco_std_record_exit(code as i16);}
 code as isize
}
#[rustc_std_internal_symbol]pub fn __rust_abort()->! {coco_runtime::process::exit(101)}
