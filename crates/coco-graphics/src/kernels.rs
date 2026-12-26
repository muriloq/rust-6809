//! Private MC6809 packet ABI. Each word is big-endian. The assembly calls
//! read their packets synchronously and never keep a pointer after returning.
//! Fill takes (destination, length, value). Remap takes (destination, length,
//! table). Copy takes (destination, source, length) and permits overlap.
//! Mask runs take (destination, destination length, runs, runs length,
//! foreground, background). Slice-derived lengths fit a target word.
use core::ptr::{read_volatile,write_volatile};
#[cfg(target_arch="mc6809")]
#[link(name="coco_graphics",kind="static")]
unsafe extern "C" { fn coco_gfx_sprite(packet:*const u8); fn coco_gfx_fill(packet:*const u8); fn coco_gfx_remap(packet:*const u8); fn coco_gfx_copy(packet:*const u8); fn coco_gfx_mask_runs(packet:*const u8)->u16; }
#[cfg(target_arch="mc6809")]
#[link(name="coco_graphics",kind="static")]
unsafe extern "C" { fn coco_gfx_remap_sg(packet:*const u8); fn coco_gfx_remap_sg_pairs(packet:*const u8); }

pub fn remap_sg(bytes:&mut[u8],ink:u8,invert:bool){
 let attribute=0x80|((ink&7)<<4);let flip=if invert{15}else{0};
 #[cfg(target_arch="mc6809")]
 {let a=(bytes.as_mut_ptr()as u16).to_be_bytes();let n=(bytes.len()as u16).to_be_bytes();unsafe{coco_gfx_remap_sg([a[0],a[1],n[0],n[1],flip,attribute].as_ptr());}}
 #[cfg(not(target_arch="mc6809"))]
 for byte in bytes{unsafe{let bits=(read_volatile(byte)&15)^flip;write_volatile(byte,if bits==0{128}else{attribute|bits});}}
}

pub fn remap_sg_pairs(bytes:&mut[u8],ink:u8,invert:bool){
 let attribute=0x80|((ink&7)<<4);let flip=if invert{15}else{0};
 let encode=|bits:u8|if bits==0{0x80}else{attribute|bits};
 let table=[encode(flip),encode(5^flip),encode(10^flip),encode(15^flip)];
 #[cfg(target_arch="mc6809")]
 {let a=(bytes.as_mut_ptr()as u16).to_be_bytes();let n=(bytes.len()as u16).to_be_bytes();let t=(table.as_ptr()as u16).to_be_bytes();unsafe{coco_gfx_remap_sg_pairs([a[0],a[1],n[0],n[1],t[0],t[1]].as_ptr());}}
 #[cfg(not(target_arch="mc6809"))]
 for byte in bytes{unsafe{write_volatile(byte,table[(read_volatile(byte)&3)as usize]);}}
}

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

/// Whole-byte, fully clipped sprite packet.
///
/// # Safety
/// Source and optional mask must contain stride*rows bytes. Destination must
/// cover every repeated row at a 32-byte stride, including a shifted spill byte
/// when its mask is nonzero. Counts must be nonzero, repeats 1/2/4, shift less
/// than 8 (0/1 for SG), and source/transparent codes canonical for kind.
/// Kind uses low bits 0/1/3 and bit 7 requests opaque replacement.
pub unsafe fn sprite_blit(bytes:&mut[u8],offset:usize,source:&[u8],mask:Option<&[u8]>,stride:u8,rows:u8,repeats:u8,shift:u8,kind:u8,transparent:u8){
 #[cfg(target_arch="mc6809")]
 {let d=(unsafe{bytes.as_mut_ptr().add(offset)}as u16).to_be_bytes();let s=(source.as_ptr()as u16).to_be_bytes();let m=mask.map_or(0,|m|m.as_ptr()as u16).to_be_bytes();
 unsafe{coco_gfx_sprite([d[0],d[1],s[0],s[1],m[0],m[1],stride,rows,repeats,shift,kind,transparent].as_ptr());}}
 #[cfg(not(target_arch="mc6809"))]
 for row in 0..rows as usize{let opaque=kind&128!=0;let kind=kind&127;for col in 0..stride as usize{
  let index=row*stride as usize+col;let source=source[index];
  if kind==3{
   for repeat in 0..repeats as usize{let at=offset+(row*repeats as usize+repeat)*32+col;
    if shift==0{if opaque{bytes[at]=if source&15==0{128}else{source};}else if source&15!=0{bytes[at]=(bytes[at]&15)|source;}}
    else{if source&10!=0{bytes[at]=(bytes[at]&15)|(source&0xf0)|5;}else if opaque{let bits=bytes[at]&10;bytes[at]=if bits==0{128}else{(bytes[at]&0xf0)|bits};}if source&5!=0{bytes[at+1]=(bytes[at+1]&15)|(source&0xf0)|10;}else if opaque{let bits=bytes[at+1]&5;bytes[at+1]=if bits==0{128}else{(bytes[at+1]&0xf0)|bits};}}
   }
  }else{
   let bits=if opaque{255}else if let Some(mask)=mask{!mask[index]}else{let diff=source^transparent;if kind==0{diff}else{let n=(diff|(diff>>1))&0x55;n|(n<<1)}};
   let value=((source&bits)as u16)<<8>>shift;let bits=(bits as u16)<<8>>shift;
   for repeat in 0..repeats as usize{let at=offset+(row*repeats as usize+repeat)*32+col;
    bytes[at]=(bytes[at]&!((bits>>8)as u8))|((value>>8)as u8);
    if bits as u8!=0{bytes[at+1]=(bytes[at+1]&!(bits as u8))|(value as u8);}
   }
  }
 }}
}
