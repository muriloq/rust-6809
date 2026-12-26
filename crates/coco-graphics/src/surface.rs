//! PT: Memória nativa e conflitos locais. EN: Native memory and local conflicts.
use crate::{*,mode::ModeColor};
use core::{marker::PhantomData,ptr::{read_volatile,write_volatile}};
/// PT: Resolução explícita dos atributos compartilhados. EN: Explicit shared-attribute resolution.
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
pub enum ColorConflictPolicy { RecolorGroup, PreserveGroupColor, RejectConflict }
/// PT: Empréstimo exclusivo de uma superfície tipada. EN: Exclusive typed surface borrow.
pub struct Surface<'a,M:VideoMode>{memory:&'a mut[u8],mode:PhantomData<M>}
impl<'a,M:VideoMode> Surface<'a,M>{
    /// PT: Valida e limpa a memória. EN: Validate and clear memory.
    pub fn new(memory:&'a mut[u8])->Result<Self>{
        if memory.len()<M::BUFFER_BYTES{return Err(Error::BufferTooSmall);}
        let s=Self{memory:&mut memory[..M::BUFFER_BYTES],mode:PhantomData};
        crate::kernels::fill(s.memory,if M::KIND>=2{0x80}else{0});Ok(s)
    }
    /// PT: Inicializa toda a memória com uma cor sem validar conteúdo anterior.
    /// EN: Initialize all memory to one color without inspecting previous contents.
    pub fn filled(memory:&'a mut[u8],color:M::Color)->Result<Self>{
        if memory.len()<M::BUFFER_BYTES{return Err(Error::BufferTooSmall);}
        let mut surface=Self{memory:&mut memory[..M::BUFFER_BYTES],mode:PhantomData};surface.clear(color);Ok(surface)
    }
    /// PT: Importa sem alterar bytes, validando SG. EN: Import unchanged bytes, validating SG.
    pub fn from_bytes(memory:&'a mut[u8])->Result<Self>{
        if memory.len()<M::BUFFER_BYTES{return Err(Error::BufferTooSmall);}
        let memory=&mut memory[..M::BUFFER_BYTES];
        if M::KIND>=2 && memory.iter().any(|v|v&0x80==0 || (M::KIND==3&&((v>>2)&3)!=(v&3))){return Err(Error::NonCanonical);}
        Ok(Self{memory,mode:PhantomData})
    }
    /// PT: Bytes somente para leitura. EN: Read-only native bytes.
    pub fn bytes(&self)->&[u8]{self.memory}
    pub(crate) fn sprite_bytes_mut(&mut self)->&mut[u8]{self.memory}
    /// PT: Converte para acesso raw exclusivo. EN: Convert into exclusive raw access.
    pub fn into_raw(self)->RawSurface<'a>{RawSurface{memory:self.memory}}
    /// PT: Canvas lógico 256×192 corrigido para 4:3. EN: 4:3-corrected logical 256×192 canvas.
    pub fn canvas(&mut self,policy:ColorConflictPolicy)->Canvas<'_,'a,M>{Canvas::new(self,policy)}
    /// PT: Canvas corrigido por modo, usando coordenadas nativas nos pixels quadrados.
    /// EN: Per-mode corrected canvas, using native coordinates for square pixels.
    pub fn display_canvas(&mut self,policy:ColorConflictPolicy)->Canvas<'_,'a,M>{Canvas::for_display(self,policy)}
    /// PT: Canvas em coordenadas nativas. EN: Native-coordinate canvas.
    pub fn native_canvas(&mut self,policy:ColorConflictPolicy)->Canvas<'_,'a,M>{Canvas::native(self,policy)}
    fn address(x:u16,y:u16)->(usize,u8,u8){
        if M::KIND==0 {let shift=(7-x%8)as u8;(y as usize*(M::WIDTH as usize/8)+x as usize/8,1<<shift,shift)}
        else if M::KIND==1{let shift=((3-x%4)*2)as u8;(y as usize*(M::WIDTH as usize/4)+x as usize/4,3<<shift,shift)}
        else if M::KIND==2{let shift=(3-(y%2)*2-x%2)as u8;((y as usize/2)*32+x as usize/2,1<<shift,shift)}
        else{(y as usize*32+x as usize/2,if x&1==0{10}else{5},0)}
    }
    /// PT: Lê um pixel nativo. EN: Read a native pixel.
    pub fn pixel(&self,x:u16,y:u16)->Result<M::Color>{
        if x>=M::WIDTH||y>=M::HEIGHT{return Err(Error::InvalidInput);}
        let(o,mask,shift)=Self::address(x,y);let b=unsafe{read_volatile(self.memory.as_ptr().add(o))};
        Ok(M::Color::from_code(if M::KIND<2{(b&mask)>>shift}else if b&mask==0{0}else{8|((b>>4)&7)}))
    }
    /// PT: Escreve um pixel com política explícita; erro não modifica o grupo.
    /// EN: Write a pixel with an explicit policy; an error leaves its group unchanged.
    pub fn write_pixel(&mut self,x:u16,y:u16,color:M::Color,policy:ColorConflictPolicy)->Result<()>{
        if x>=M::WIDTH||y>=M::HEIGHT{return Err(Error::InvalidInput);}
        let(o,mask,shift)=Self::address(x,y);let old=unsafe{read_volatile(self.memory.as_ptr().add(o))};let code=color.code();
        let value=if M::KIND<2{(old&!mask)|(code<<shift)}else{
            if code&8==0{let bits=old&15&!mask;if bits==0{0x80}else{(old&0xf0)|bits}}
            else{
                let wanted=(code&7)<<4;let others=(old&15)&!mask;
                if others!=0 && old&0x70!=wanted && policy==ColorConflictPolicy::RejectConflict{return Err(Error::ColorConflict);}
                let ink=if policy==ColorConflictPolicy::PreserveGroupColor && old&15!=0{old&0x70}else{wanted};
                0x80|ink|(old&15)|mask
            }
        };
        unsafe{write_volatile(self.memory.as_mut_ptr().add(o),value);}Ok(())
    }
    /// PT: Rejeita recoloração de vizinhos. EN: Reject recoloring of neighbors.
    pub fn try_set_pixel(&mut self,x:u16,y:u16,color:M::Color)->Result<()>{self.write_pixel(x,y,color,ColorConflictPolicy::RejectConflict)}
    /// PT: Inverte bits sem mudar atributos; reversível inclusive no cursor SG.
    /// EN: Invert bits without changing attributes; reversible even for an SG cursor.
    pub fn toggle_pixel(&mut self,x:u16,y:u16)->Result<()>{
        if x>=M::WIDTH||y>=M::HEIGHT{return Err(Error::InvalidInput);}
        let(o,mask,_)=Self::address(x,y);unsafe{let p=self.memory.as_mut_ptr().add(o);write_volatile(p,read_volatile(p)^mask);}Ok(())
    }
    /// PT: Limpa toda a superfície. EN: Clear the whole surface.
    pub fn clear(&mut self,color:M::Color){
        let c=color.code();let b=if M::KIND==0{if c==0{0}else{255}}else if M::KIND==1{c*0x55}else if c&8==0{0x80}else{0x8f|((c&7)<<4)};
        crate::kernels::fill(self.memory,b);
    }
    /// Recolor canonical extended-SG pairs using four occupancy entries.
    /// Other mode kinds are rejected without changing bytes.
    pub fn recolor_sg(&mut self,ink:Ink,invert:bool)->Result<()>{
        if M::KIND!=3{return Err(Error::Unsupported);}
        crate::kernels::remap_sg_pairs(self.memory,ink as u8,invert);Ok(())
    }
    /// Draw a one-pixel outline in native coordinates. The bounds must be
    /// entirely inside the surface. Empty rectangles do nothing.
    /// If an SG color conflict occurs, earlier edges can remain drawn.
    pub fn outline(&mut self,x:u16,y:u16,width:u16,height:u16,color:M::Color,policy:ColorConflictPolicy)->Result<()>{
        if width==0||height==0{return Ok(());}
        if x>=M::WIDTH||y>=M::HEIGHT||width>M::WIDTH-x||height>M::HEIGHT-y{return Err(Error::InvalidInput);}
        let right=x+width-1;let bottom=y+height-1;
        self.span(x,y,width,color,policy)?;
        if height>1{self.span(x,bottom,width,color,policy)?;}
        for row in y+1..bottom{
            self.write_pixel(x,row,color,policy)?;
            if width>1{self.write_pixel(right,row,color,policy)?;}
        }
        Ok(())
    }

    /// PT: Preenche intervalo horizontal nativo [x,x+width). EN: Fill a native horizontal span.
    /// With RejectConflict, checks all SG groups before changing the span.
    pub fn span(&mut self,x:u16,y:u16,width:u16,color:M::Color,policy:ColorConflictPolicy)->Result<()>{
        if y>=M::HEIGHT||x>M::WIDTH||width>M::WIDTH-x{return Err(Error::InvalidInput);}
        let end=x+width;let mut at=x;
        let group=if M::KIND==0{8}else if M::KIND==1{4}else{2};
        if M::KIND>=2&&policy==ColorConflictPolicy::RejectConflict&&color.code()&8!=0{
            let mut first=x;
            let wanted=(color.code()&7)<<4;
            while first<end{
                let(offset,mask,_)=Self::address(first,y);
                let old=unsafe{read_volatile(self.memory.as_ptr().add(offset))};
                if old&15&!mask!=0&&old&0x70!=wanted{return Err(Error::ColorConflict);}
                first=(first|1)+1;
            }
        }
        while at<end && at%group!=0{self.write_pixel(at,y,color,policy)?;at+=1;}
        // SG4 shares attributes vertically; SG reject/preserve must inspect groups.
        if M::KIND<2 || (M::KIND==3&&policy==ColorConflictPolicy::RecolorGroup){
            let stop=end-end%group;
            if stop>at{
                let c=color.code();let byte=if M::KIND==0{if c==0{0}else{255}}else if M::KIND==1{c*0x55}else if c==0{0x80}else{0x8f|((c&7)<<4)};
                let(o,_,_)=Self::address(at,y);crate::kernels::fill(&mut self.memory[o..o+((stop-at)/group)as usize],byte);at=stop;
            }
        }
        while at<end{self.write_pixel(at,y,color,policy)?;at+=1;}Ok(())
    }
    /// PT: Cópia com sobreposição, em coordenadas nativas. EN: Overlap-safe native copy.
    /// An SG color conflict can leave earlier destination pixels changed.
    pub fn copy_within(&mut self,from:(u16,u16),size:(u16,u16),to:(u16,u16),policy:ColorConflictPolicy)->Result<()>{
        for p in [from,to]{if p.0>M::WIDTH||p.1>M::HEIGHT||size.0>M::WIDTH-p.0||size.1>M::HEIGHT-p.1{return Err(Error::InvalidInput);}}
        let unit=if M::KIND==0{8}else if M::KIND==1{4}else{2};
        if (M::KIND<2||M::KIND==3&&policy==ColorConflictPolicy::RecolorGroup) && from.0%unit==0&&to.0%unit==0&&size.0%unit==0{
            let stride=M::BUFFER_BYTES/M::HEIGHT as usize;
            for step in 0..size.1 as usize{let y=if to.1>from.1{size.1 as usize-1-step}else{step};
                // SAFETY: Both rectangles were checked above and this path
                // uses whole bytes within each row.
                unsafe { crate::kernels::copy(self.memory,(from.1 as usize+y)*stride+from.0 as usize/unit as usize,(to.1 as usize+y)*stride+to.0 as usize/unit as usize,size.0 as usize/unit as usize); }}
            return Ok(());
        }
        for dy in 0..size.1{let y=if to.1>from.1{size.1-1-dy}else{dy};
            for dx in 0..size.0{let x=if to.0>from.0{size.0-1-dx}else{dx};let c=self.pixel(from.0+x,from.1+y)?;self.write_pixel(to.0+x,to.1+y,c,policy)?;}}
        Ok(())
    }
}
impl<M:BitmapMode> Surface<'_,M>{
    /// PT: Pixel independente. EN: Independent bitmap pixel.
    pub fn set_pixel(&mut self,x:u16,y:u16,color:M::Color)->Result<()>{self.try_set_pixel(x,y,color)}
}
impl<M:Semigraphics> Surface<'_,M>{
    /// PT: Substitui um grupo inteiro: máscara 4 bits em SG4, 2 nos estendidos.
    /// EN: Replace a complete group: 4-bit mask in SG4, 2-bit mask in extended SG.
    pub fn write_group(&mut self,group_x:u16,group_y:u16,mask:u8,ink:Ink)->Result<()>{
        if group_x>=32||group_y>=M::HEIGHT/M::GROUP_HEIGHT||mask>if M::KIND==2{15}else{3}{return Err(Error::InvalidInput);}
        let bits=if M::KIND==2{mask}else{(if mask&2!=0{10}else{0})|(if mask&1!=0{5}else{0})};
        let value=0x80|((ink as u8)<<4)|bits;
        unsafe{write_volatile(self.memory.as_mut_ptr().add(group_y as usize*32+group_x as usize),value);}Ok(())
    }
}
impl<M:ExtendedSemigraphics> Surface<'_,M>{
    /// PT: Escreve o par completo. EN: Write the complete pair.
    pub fn write_pair(&mut self,pair_x:u16,y:u16,ink:Ink,left:bool,right:bool)->Result<()>{self.write_group(pair_x,y,((left as u8)<<1)|right as u8,ink)}
    /// PT: Permite recolorir o vizinho. EN: Permit recoloring the neighbor.
    pub fn set_pixel_recoloring_pair(&mut self,x:u16,y:u16,color:SgColor)->Result<()>{self.write_pixel(x,y,color,ColorConflictPolicy::RecolorGroup)}
}
/// PT: Memória arbitrária, inclusive caracteres alfanuméricos. EN: Arbitrary memory, including alphanumeric bytes.
pub struct RawSurface<'a>{memory:&'a mut[u8]}
impl<'a> RawSurface<'a>{
    /// PT: Empresta bytes sem interpretação. EN: Borrow uninterpreted bytes.
    pub fn new(memory:&'a mut[u8])->Self{Self{memory}}
    /// PT: Bytes arbitrários. EN: Arbitrary mutable bytes.
    pub fn bytes_mut(&mut self)->&mut[u8]{self.memory}
    /// PT: Transforma todos os bytes por uma tabela de 256 entradas; revalide SG antes de usar pixels tipados.
    /// EN: Transform every byte through a 256-entry table; revalidate SG before typed pixel access.
    pub fn remap_bytes(&mut self,table:&[u8;256]){crate::kernels::remap(self.memory,table);}
    /// Recolor SG pixel bits, optionally swapping foreground and background.
    /// Retains all four low bits of arbitrary raw patterns; every output
    /// receives the new ink and SG flag. Typed surfaces use a four-entry map.
    pub fn recolor_sg(&mut self,ink:Ink,invert:bool){crate::kernels::remap_sg(self.memory,ink as u8,invert);}
    /// PT: Entrega o empréstimo raw ao proprietário do vídeo. EN: Transfer the raw borrow to a video owner.
    pub fn into_bytes(self)->&'a mut[u8]{self.memory}
    /// PT: Revalida antes de desenhar pixels tipados. EN: Revalidate before drawing typed pixels.
    pub fn surface<M:VideoMode>(&mut self)->Result<Surface<'_,M>>{Surface::from_bytes(self.memory)}
}

/// A video owner's cached surface borrow. Raw extraction invalidates its proof.
/// The ordinary `Surface` layout stays unchanged for graphics-only programs.
/// Mutable access is restricted to operations preserving canonical encoding.
pub struct ValidatedSurface<'a,M:VideoMode>{surface:Surface<'a,M>,validated:Option<&'a mut bool>}
impl<'a,M:VideoMode> ValidatedSurface<'a,M>{
    /// Validate an allocation without retaining a proof in an owner.
    pub fn from_bytes(memory:&'a mut[u8])->Result<Self>{Ok(Self{surface:Surface::from_bytes(memory)?,validated:None})}
    /// Borrow a video owner's previously validated allocation.
    ///
    /// # Safety
    /// A true flag must describe this exact allocation and mode. Reset it
    /// before raw mutation or replacement. Raw extraction resets it here.
    pub unsafe fn from_cached_bytes(memory:&'a mut[u8],validated:&'a mut bool)->Result<Self>{
        if memory.len()<M::BUFFER_BYTES{return Err(Error::BufferTooSmall);}
        if !*validated{let _=Surface::<M>::from_bytes(&mut *memory)?;*validated=true;}
        Ok(Self{surface:Surface{memory:&mut memory[..M::BUFFER_BYTES],mode:PhantomData},validated:Some(validated)})
    }
    /// Convert to raw access, discarding the owner's retained proof.
    pub fn into_raw(self)->RawSurface<'a>{if let Some(validated)=self.validated{*validated=false;}self.surface.into_raw()}
    /// Set every pixel to one color.
    pub fn clear(&mut self,color:M::Color){self.surface.clear(color)}
    /// Draw a checked native outline.
    pub fn outline(&mut self,x:u16,y:u16,w:u16,h:u16,color:M::Color,policy:ColorConflictPolicy)->Result<()>{self.surface.outline(x,y,w,h,color,policy)}
    /// Draw a checked native horizontal span.
    pub fn span(&mut self,x:u16,y:u16,w:u16,color:M::Color,policy:ColorConflictPolicy)->Result<()>{self.surface.span(x,y,w,color,policy)}
    /// Write a pixel with an explicit shared-color policy.
    pub fn write_pixel(&mut self,x:u16,y:u16,color:M::Color,policy:ColorConflictPolicy)->Result<()>{self.surface.write_pixel(x,y,color,policy)}
    /// Toggle occupancy while retaining attributes.
    pub fn toggle_pixel(&mut self,x:u16,y:u16)->Result<()>{self.surface.toggle_pixel(x,y)}
    /// Copy a checked native rectangle.
    pub fn copy_within(&mut self,from:(u16,u16),size:(u16,u16),to:(u16,u16),policy:ColorConflictPolicy)->Result<()>{self.surface.copy_within(from,size,to,policy)}
    /// Recolor canonical extended SG pixel pairs.
    pub fn recolor_sg(&mut self,ink:Ink,invert:bool)->Result<()>{self.surface.recolor_sg(ink,invert)}
    /// Borrow a logical 256x192 canvas.
    pub fn canvas(&mut self,policy:ColorConflictPolicy)->Canvas<'_,'a,M>{self.surface.canvas(policy)}
}
impl<'a,M:VideoMode> core::ops::Deref for ValidatedSurface<'a,M>{
    type Target=Surface<'a,M>;
    fn deref(&self)->&Self::Target{&self.surface}
}
