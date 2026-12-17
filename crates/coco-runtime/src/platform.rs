//! Shared native descriptor boundary. Names retain their historical ABI; the
//! implementation is built once by platform_services, without Rust std.
#[cfg(any(target_os="decb",target_os="os9"))]
unsafe extern "C" {
 pub fn coco_std_open(p:*const u8,mode:i16)->i16;
 pub fn coco_std_close(fd:i16)->i16;pub fn coco_std_dup(fd:i16)->i16;
 pub fn coco_std_read(fd:i16,p:*mut u8,n:u16)->i16;pub fn coco_std_write(fd:i16,p:*const u8,n:u16)->i16;
 pub fn coco_std_seek(fd:i16,pos:u32)->i16;pub fn coco_std_tell(fd:i16,pos:*mut u32)->i16;
 pub fn coco_std_sync(fd:i16)->i16;pub fn coco_std_set_len(fd:i16,size:u32)->i16;pub fn coco_std_file_size(fd:i16,size:*mut u32)->i16;
 pub fn coco_std_stat(p:*const u8,size:*mut u32,kind:*mut i16)->i16;
 pub fn coco_std_rename(a:*const u8,b:*const u8)->i16;pub fn coco_std_remove(p:*const u8)->i16;
 pub fn coco_std_is_terminal(fd:i16)->i16;
 pub fn coco_service_dir_close(fd:i16)->i16;
}
#[cfg(target_os="os9")]
unsafe extern "C" {
 pub fn coco_std_file_kind(fd:i16,kind:*mut i16)->i16;
 pub fn coco_std_readonly(fd:i16,value:i16)->i16;pub fn coco_std_chmod(p:*const u8,value:i16)->i16;
 pub fn coco_std_getcwd(p:*mut u8,n:u16)->i16;pub fn coco_std_chdir(p:*const u8)->i16;
 pub fn coco_std_mkdir(p:*const u8)->i16;pub fn coco_std_rmdir(p:*const u8)->i16;
 pub fn coco_runtime_capture_args(argc:i16,argv:*const *const u8)->i16;
 pub fn coco_runtime_argc()->i16;pub fn coco_runtime_arg(index:i16)->*const core::ffi::c_char;
}
