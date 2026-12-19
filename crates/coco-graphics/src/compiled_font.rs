//! PT: Fontes compiladas em rotinas 6809 por glifo. EN: Fonts compiled to per-glyph 6809 routines.
//! Generate descriptors with tools/compile_fonts.py. Positions use native mode
//! coordinates. Rendering is opaque, with no clipping, allocation or ROM calls.
use crate::{ColorConflictPolicy,Error,Result};
/// PT: Pacote ABI das rotinas geradas; ponteiro em X. EN: Generated routine ABI packet; pointer in X.
#[repr(C)]
pub struct GlyphPacket { pub destination:*mut u8, pub foreground:u8, pub background:u8 }
/// PT: Rotina de um glifo/alinhamento. EN: One glyph/alignment routine.
pub type GlyphRoutine=unsafe extern "C" fn(*const GlyphPacket);
/// PT: Tabela de alinhamentos para um código Latin-1. EN: Alignment table for one Latin-1 code.
pub struct CompiledGlyph { pub code:u8, pub routines:&'static[GlyphRoutine] }
/// PT: Descritor gerado de fonte e layout físico. EN: Generated font and physical layout descriptor.
pub struct CompiledFont {
    width:u16,height:u16,bytes:usize,kind:u8,
    glyph_width:u16,glyph_height:u16,x_step:u16,
    glyphs:&'static[CompiledGlyph],
}
impl CompiledFont {
    /// PT: Geometria nativa (largura, altura, bytes, família de layout).
    /// EN: Native geometry (width, height, bytes, layout family).
    pub const fn geometry(&self)->(u16,u16,usize,u8){(self.width,self.height,self.bytes,self.kind)}
    /// PT: Retângulo opaco de um glifo. EN: Opaque glyph rectangle.
    pub const fn cell_size(&self)->(u16,u16){(self.glyph_width,self.glyph_height)}
    /// PT: Alinhamento horizontal aceito. EN: Accepted horizontal alignment.
    pub const fn x_step(&self)->u16{self.x_step}

    /// PT: Constrói descritor confiável gerado. EN: Construct a trusted generated descriptor.
    /// # Safety
    /// All routines must obey GlyphPacket's ABI, preserve Y/U/DP/S and return
    /// normally. Their writes must be confined to the stated glyph rectangle
    /// with correct packed layout, stride and alignment. For each code, provide
    /// (pixels_per_byte / x_step) * vertical_phases routines, x phase first;
    /// SG4 has two vertical phases, other modes one. Geometry/kind/bytes must
    /// match a supported native mode. x_step divides pixels_per_byte.
    pub const unsafe fn from_generated(width:u16,height:u16,bytes:usize,kind:u8,glyph_width:u16,glyph_height:u16,x_step:u16,glyphs:&'static[CompiledGlyph])->Self{
        Self{width,height,bytes,kind,glyph_width,glyph_height,x_step,glyphs}
    }
    /// PT: Desenha um código Latin-1, validando tudo antes de escrever. EN: Draw a Latin-1 code, validating before any write.
    /// Fore/background are native repeated bytes: monochrome 0/255, two-bit
    /// 0/85/170/255, semigraphics 0x8n0 or 0x8nf with the SAME color attribute.
    /// SG requires RecolorGroup: untouched blocks in touched bytes may change
    /// ink color. Margins belong to the caller; include them in source glyphs
    /// for opaque cell clearing. Unsupported glyphs/alignment return an error.
    pub fn draw(&self,memory:&mut[u8],x:u16,y:u16,code:u8,foreground:u8,background:u8,policy:ColorConflictPolicy)->Result<()>{
        if memory.len()<self.bytes{return Err(Error::BufferTooSmall);}
        if x as u32+self.glyph_width as u32>self.width as u32||y as u32+self.glyph_height as u32>self.height as u32||x%self.x_step!=0{return Err(Error::InvalidInput);}
        let valid=|v:u8|match self.kind{0=>v==0||v==255,1=>v%85==0,_=>v&0x80!=0&&(v&15==0||v&15==15)};
        if !valid(foreground)||!valid(background){return Err(Error::InvalidInput);}
        if self.kind>=2{
            if policy!=ColorConflictPolicy::RecolorGroup{return Err(Error::Unsupported);}
            if foreground&0xf0!=background&0xf0{return Err(Error::InvalidInput);}
        }
        let ppb=match self.kind{0=>8,1=>4,_=>2};
        let phase=(if self.kind==2{y%2}else{0})*(ppb/self.x_step)+(x%ppb)/self.x_step;
        let glyph=self.glyphs.iter().find(|g|g.code==code).ok_or(Error::Unsupported)?;
        let routine=glyph.routines.get(phase as usize).ok_or(Error::Unsupported)?;
        let offset=match self.kind{0=>y as usize*(self.width as usize/8)+x as usize/8,1=>y as usize*(self.width as usize/4)+x as usize/4,2=>(y as usize/2)*32+x as usize/2,_=>y as usize*32+x as usize/2};
        let packet=GlyphPacket{destination:unsafe{memory.as_mut_ptr().add(offset)},foreground,background};
        unsafe{routine(&packet)};Ok(())
    }
}
