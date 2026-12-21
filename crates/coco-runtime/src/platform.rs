//! Shared native descriptor boundary. Names retain their historical ABI; the
//! implementation is built once by platform_services, without Rust std.
#[cfg(any(target_os="decb",target_os="os9"))]
unsafe extern "C" {

#[doc = "PT: Operação `coco_std_open`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `coco_std_open`; arguments and return follow the signature under the type contract in the library guide."]
pub fn coco_std_open(p:*const u8,mode:i16)->i16;

#[doc = "PT: Operação `coco_std_close`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `coco_std_close`; arguments and return follow the signature under the type contract in the library guide."]
pub fn coco_std_close(fd:i16)->i16;
#[doc = "PT: Operação `coco_std_dup`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `coco_std_dup`; arguments and return follow the signature under the type contract in the library guide."]
pub fn coco_std_dup(fd:i16)->i16;

/// # Safety
/// The caller must supply a valid descriptor and a writable region of at
/// least `n` bytes. The pointer is borrowed for this call only. The native
/// implementation may access at most `n` bytes and returns a count in
/// `0..=n` or -1 with errno. Limit `n` to `i16::MAX`.
pub fn coco_std_read(fd:i16,p:*mut u8,n:u16)->i16;
/// # Safety
/// The caller must supply a valid descriptor and a readable region of at
/// least `n` initialized bytes. The pointer is borrowed for this call only.
/// The native implementation may read at most `n` bytes and returns a count
/// in `0..=n` or -1 with errno. Limit `n` to `i16::MAX`.
pub fn coco_std_write(fd:i16,p:*const u8,n:u16)->i16;

#[doc = "PT: Operação `coco_std_seek`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `coco_std_seek`; arguments and return follow the signature under the type contract in the library guide."]
pub fn coco_std_seek(fd:i16,pos:u32)->i16;
#[doc = "PT: Operação `coco_std_tell`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `coco_std_tell`; arguments and return follow the signature under the type contract in the library guide."]
pub fn coco_std_tell(fd:i16,pos:*mut u32)->i16;

#[doc = "PT: Operação `coco_std_sync`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `coco_std_sync`; arguments and return follow the signature under the type contract in the library guide."]
pub fn coco_std_sync(fd:i16)->i16;
#[doc = "PT: Operação `coco_std_set_len`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `coco_std_set_len`; arguments and return follow the signature under the type contract in the library guide."]
pub fn coco_std_set_len(fd:i16,size:u32)->i16;
#[doc = "PT: Operação `coco_std_file_size`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `coco_std_file_size`; arguments and return follow the signature under the type contract in the library guide."]
pub fn coco_std_file_size(fd:i16,size:*mut u32)->i16;

#[doc = "PT: Operação `coco_std_stat`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `coco_std_stat`; arguments and return follow the signature under the type contract in the library guide."]
pub fn coco_std_stat(p:*const u8,size:*mut u32,kind:*mut i16)->i16;

#[doc = "PT: Operação `coco_std_rename`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `coco_std_rename`; arguments and return follow the signature under the type contract in the library guide."]
pub fn coco_std_rename(a:*const u8,b:*const u8)->i16;
#[doc = "PT: Operação `coco_std_remove`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `coco_std_remove`; arguments and return follow the signature under the type contract in the library guide."]
pub fn coco_std_remove(p:*const u8)->i16;

#[doc = "PT: Operação `coco_std_is_terminal`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `coco_std_is_terminal`; arguments and return follow the signature under the type contract in the library guide."]
pub fn coco_std_is_terminal(fd:i16)->i16;

#[doc = "PT: Operação `coco_service_dir_close`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `coco_service_dir_close`; arguments and return follow the signature under the type contract in the library guide."]
pub fn coco_service_dir_close(fd:i16)->i16;
}
#[cfg(target_os="os9")]
unsafe extern "C" {

#[doc = "PT: Operação `coco_std_file_kind`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `coco_std_file_kind`; arguments and return follow the signature under the type contract in the library guide."]
pub fn coco_std_file_kind(fd:i16,kind:*mut i16)->i16;

#[doc = "PT: Operação `coco_std_readonly`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `coco_std_readonly`; arguments and return follow the signature under the type contract in the library guide."]
pub fn coco_std_readonly(fd:i16,value:i16)->i16;
#[doc = "PT: Operação `coco_std_chmod`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `coco_std_chmod`; arguments and return follow the signature under the type contract in the library guide."]
pub fn coco_std_chmod(p:*const u8,value:i16)->i16;

#[doc = "PT: Operação `coco_std_getcwd`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `coco_std_getcwd`; arguments and return follow the signature under the type contract in the library guide."]
pub fn coco_std_getcwd(p:*mut u8,n:u16)->i16;
#[doc = "PT: Operação `coco_std_chdir`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `coco_std_chdir`; arguments and return follow the signature under the type contract in the library guide."]
pub fn coco_std_chdir(p:*const u8)->i16;

#[doc = "PT: Operação `coco_std_mkdir`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `coco_std_mkdir`; arguments and return follow the signature under the type contract in the library guide."]
pub fn coco_std_mkdir(p:*const u8)->i16;
#[doc = "PT: Operação `coco_std_rmdir`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `coco_std_rmdir`; arguments and return follow the signature under the type contract in the library guide."]
pub fn coco_std_rmdir(p:*const u8)->i16;

#[doc = "PT: Operação `coco_runtime_capture_args`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `coco_runtime_capture_args`; arguments and return follow the signature under the type contract in the library guide."]
pub fn coco_runtime_capture_args(argc:i16,argv:*const *const u8)->i16;

#[doc = "PT: Operação `coco_runtime_argc`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `coco_runtime_argc`; arguments and return follow the signature under the type contract in the library guide."]
pub fn coco_runtime_argc()->i16;
#[doc = "PT: Operação `coco_runtime_arg`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `coco_runtime_arg`; arguments and return follow the signature under the type contract in the library guide."]
pub fn coco_runtime_arg(index:i16)->*const core::ffi::c_char;
}
