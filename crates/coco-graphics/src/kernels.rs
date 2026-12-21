//! Private MC6809 packet ABI. Each word is big-endian. The assembly calls
//! read their packets synchronously and never keep a pointer after returning.
//! Fill takes (destination, length, value). Remap takes (destination, length,
//! table). Copy takes (destination, source, length) and permits overlap.
//! Mask runs take (destination, destination length, runs, runs length,
//! foreground, background). Slice-derived lengths fit a target word.
use core::ptr::{read_volatile,write_volatile};
#[cfg(target_arch="mc6809")]
#[link(name="coco_graphics",kind="static")]
unsafe extern "C" { fn coco_gfx_fill(packet:*const u8); fn coco_gfx_remap(packet:*const u8); fn coco_gfx_copy(packet:*const u8); fn coco_gfx_mask_runs(packet:*const u8)->u16; }

#[doc = "PT: Operação `fill`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `fill`; arguments and return follow the signature under the type contract in the library guide."]
pub fn fill(bytes:&mut[u8],value:u8){
    #[cfg(target_arch="mc6809")]
    {let a=(bytes.as_mut_ptr()as u16).to_be_bytes();let n=(bytes.len()as u16).to_be_bytes();unsafe{coco_gfx_fill([a[0],a[1],n[0],n[1],value].as_ptr());}}
    #[cfg(not(target_arch="mc6809"))]
    for b in bytes {unsafe{write_volatile(b,value);}}
}

/// Copy a byte span within the buffer, including overlapping spans.
///
/// # Safety
/// Both offsets and both full spans must lie within the buffer.
pub unsafe fn copy(bytes:&mut[u8],from:usize,to:usize,count:usize){
    #[cfg(target_arch="mc6809")]
    {let d=(unsafe{bytes.as_mut_ptr().add(to)}as u16).to_be_bytes();let s=(unsafe{bytes.as_ptr().add(from)}as u16).to_be_bytes();let n=(count as u16).to_be_bytes();unsafe{coco_gfx_copy([d[0],d[1],s[0],s[1],n[0],n[1]].as_ptr());}}
    #[cfg(not(target_arch="mc6809"))]
    for step in 0..count{let i=if to>from{count-1-step}else{step};unsafe{let v=read_volatile(bytes.as_ptr().add(from+i));write_volatile(bytes.as_mut_ptr().add(to+i),v);}}
}

#[cfg(target_arch="mc6809")]
pub fn mask_runs(bytes:&mut[u8],runs:&[u8],foreground:u8,background:u8)->u16{
 let a=(bytes.as_mut_ptr()as u16).to_be_bytes();let n=(bytes.len()as u16).to_be_bytes();
 let r=(runs.as_ptr()as u16).to_be_bytes();let z=(runs.len()as u16).to_be_bytes();
 unsafe{coco_gfx_mask_runs([a[0],a[1],n[0],n[1],r[0],r[1],z[0],z[1],foreground,background].as_ptr())}
}

pub fn remap(bytes:&mut[u8],table:&[u8;256]){
 #[cfg(target_arch="mc6809")]
 {let a=(bytes.as_mut_ptr()as u16).to_be_bytes();let n=(bytes.len()as u16).to_be_bytes();let t=(table.as_ptr()as u16).to_be_bytes();unsafe{coco_gfx_remap([a[0],a[1],n[0],n[1],t[0],t[1]].as_ptr());}}
 #[cfg(not(target_arch="mc6809"))]
 for b in bytes{unsafe{let p=b as*mut u8;write_volatile(p,table[read_volatile(p)as usize]);}}
}
