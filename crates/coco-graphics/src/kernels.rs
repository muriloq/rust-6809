use core::ptr::{read_volatile,write_volatile};
#[cfg(target_arch="mc6809")]
#[link(name="coco_graphics",kind="static")]
unsafe extern "C" { fn coco_gfx_fill(packet:*const u8); fn coco_gfx_copy(packet:*const u8); }

#[doc = "PT: Operação `fill`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `fill`; arguments and return follow the signature under the type contract in the library guide."]
pub fn fill(bytes:&mut[u8],value:u8){
    #[cfg(target_arch="mc6809")]
    {let a=(bytes.as_mut_ptr()as u16).to_be_bytes();let n=(bytes.len()as u16).to_be_bytes();unsafe{coco_gfx_fill([a[0],a[1],n[0],n[1],value].as_ptr());}}
    #[cfg(not(target_arch="mc6809"))]
    for b in bytes {unsafe{write_volatile(b,value);}}
}

#[doc = "PT: Operação `copy`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `copy`; arguments and return follow the signature under the type contract in the library guide."]
pub fn copy(bytes:&mut[u8],from:usize,to:usize,count:usize){
    #[cfg(target_arch="mc6809")]
    {let d=(unsafe{bytes.as_mut_ptr().add(to)}as u16).to_be_bytes();let s=(unsafe{bytes.as_ptr().add(from)}as u16).to_be_bytes();let n=(count as u16).to_be_bytes();unsafe{coco_gfx_copy([d[0],d[1],s[0],s[1],n[0],n[1]].as_ptr());}}
    #[cfg(not(target_arch="mc6809"))]
    for step in 0..count{let i=if to>from{count-1-step}else{step};unsafe{let v=read_volatile(bytes.as_ptr().add(from+i));write_volatile(bytes.as_mut_ptr().add(to+i),v);}}
}
