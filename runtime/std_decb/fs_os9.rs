//! Native hierarchical paths. OS-9 RBF has no symbolic links.
use super::*;
unsafe extern "C"{
 fn coco_std_mkdir(p:*const u8)->i16;
 fn coco_std_rmdir(p:*const u8)->i16;
 fn coco_std_getcwd(p:*mut u8,n:u16)->i16;
}
pub(crate) fn current_dir()->io::Result<PathBuf>{
 let mut out=[0;128];checked(unsafe{coco_std_getcwd(out.as_mut_ptr(),128)})?;
 let end=out.iter().position(|&b|b==0).ok_or(io::ErrorKind::InvalidData)?;
 let path=core::str::from_utf8(&out[..end]).map_err(|_|io::ErrorKind::InvalidData)?;
 if !path.starts_with('/') {return Err(io::ErrorKind::InvalidData.into());}
 Ok(PathBuf::from(path))
}
pub fn canonicalize<P:AsRef<Path>>(p:P)->io::Result<PathBuf>{
 // Checking the original path first preserves errors such as file/../name.
 metadata(p.as_ref())?;
 let absolute=crate::path::absolute(p)?;let mut result=PathBuf::new();
 for component in absolute.components(){use crate::path::Component;match component{
  Component::ParentDir=>{result.pop();},Component::CurDir=>{},other=>result.push(other.as_os_str()),
 }}
 Ok(result)
}
pub fn create_dir<P:AsRef<Path>>(p:P)->io::Result<()>{let name=native_path(p.as_ref())?;checked(unsafe{coco_std_mkdir(name.as_ptr().cast())})?;Ok(())}
pub fn create_dir_all<P:AsRef<Path>>(p:P)->io::Result<()>{
 let p=p.as_ref();if p.as_os_str().is_empty(){return Ok(());}
 match create_dir(p){Ok(())=>Ok(()),Err(e)=>{
  if metadata(p).map(|m|m.is_dir()).unwrap_or(false){return Ok(());}
  if e.kind()!=io::ErrorKind::NotFound{return Err(e);}
  if let Some(parent)=p.parent(){create_dir_all(parent)?;}
  match create_dir(p){Err(e)if metadata(p).map(|m|m.is_dir()).unwrap_or(false)=>Ok(()),r=>r}
 }}
}
pub fn remove_dir<P:AsRef<Path>>(p:P)->io::Result<()>{let name=native_path(p.as_ref())?;checked(unsafe{coco_std_rmdir(name.as_ptr().cast())})?;Ok(())}
pub fn remove_dir_all<P:AsRef<Path>>(p:P)->io::Result<()>{
 let p=p.as_ref();if !metadata(p)?.is_dir(){return Err(io::ErrorKind::NotADirectory.into());}
 for entry in read_dir(p)?{let entry=entry?;if entry.file_type()?.is_dir(){remove_dir_all(entry.path())?;}else{remove_file(entry.path())?;}}
 remove_dir(p)
}
