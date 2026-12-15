#[cfg(target_os="os9")]
pub fn attributes(path:&str)->u16{unsafe extern "C"{fn coco_test_attributes(path:*const u8)->u16;}let mut name=[0u8;32];assert!(path.len()<32);name[..path.len()].copy_from_slice(path.as_bytes());unsafe{coco_test_attributes(name.as_ptr())}}
#[cfg(not(target_os="os9"))]
pub fn attributes(path:&str)->u16{
 use std::os::unix::fs::PermissionsExt;
 let m=std::fs::metadata(path).unwrap();let mode=m.permissions().mode();
 let mut flags=if m.is_dir(){128}else{0};
 for (unix,os9)in [(0o400,1),(0o200,2),(0o100,4),(0o004,8),(0o002,16),(0o001,32)]{if mode&unix!=0{flags|=os9;}}
 flags
}
