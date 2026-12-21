//! PT: Vídeo alocado pelo driver, sem acesso a registradores na aplicação.
//! EN: Driver-allocated video without application register access.
use crate::*;
use coco_runtime::{device::{self,Session,Mappings,VdgCursor,VdgGraphics,VdgScreen,VdgSelection},fs::File};
pub use coco_runtime::device::Os9Level;
pub struct Os9Display{session:Session,mappings:Mappings,address:Option<u16>,mode:Mode,graphics:bool,cursor:VdgCursor}
impl Os9Display{
    /// Discover the path's supported modes before switching its display.
    pub fn probe(file:&File,level:Os9Level)->Result<VideoCapabilities>{
        Ok(os9_capabilities(level,device::vdg_extension(file)?))
    }

    /// PT: Abre a exibição do modo indicado. EN: Open the requested mode's display.
    /// # Safety
    /// PT: Console VDG exclusivo, inicialmente alfanumérico, sem alocação gráfica
    /// anterior. O nível deve corresponder ao kernel. EN: Exclusive VDG console,
    /// initially alpha, with no prior graphics allocation. Supply the real kernel level.
    pub unsafe fn open(file:File,mode:Mode,level:Os9Level,config:DisplayConfig)->Result<Self>{
        if level==Os9Level::Two&&mode.extended_sg(){return Err(Error::Unsupported);}
        let session=Session::new(file,false)?;
        let mappings=Mappings::new(level)?;
        let mut this=Self{session,mappings,address:None,mode,graphics:false,cursor:VdgCursor{column:0,row:0}};
        this.session.prepare_vdg(level)?;
        let alpha=unsafe{this.mappings.acquire_screen(&this.session,VdgScreen::Alpha)?};
        this.cursor=this.session.vdg_cursor()?;
        let needs_companion=!base_mode(mode);
        if needs_companion&&!os9_capabilities(level,this.session.vdg_extension()?).supports_mode(mode){
            return Err(Error::Unsupported);
        }
        this.session.set_vdg_cursor_visible(false)?;
        let address=if matches!(mode,Mode::Vdg|Mode::Sg4){alpha}else{
            this.graphics=true;
            this.session.set_vdg_graphics(graphics(mode),config.css()!=0)?;
            let address=unsafe{this.mappings.acquire_screen(&this.session,VdgScreen::Graphics)?};
            if needs_companion{this.session.select_vdg_extension(selection(mode,config))?;}
            address
        };
        if address==0 || (address as usize).checked_add(mode.bytes()).is_none(){return Err(Error::InvalidInput);}
        this.address=Some(address);Ok(this)
    }
}
fn base_mode(mode:Mode)->bool { matches!(mode,Mode::Vdg|Mode::Sg4|Mode::Pmode3|Mode::Pmode4) }
fn can_recolor(mode:Mode)->bool { !matches!(mode,Mode::Vdg|Mode::Sg4)&&!mode.extended_sg() }
fn os9_capabilities(level:Os9Level,extension:Option<u16>)->VideoCapabilities{
    let mut caps=VideoCapabilities::default();
    let extension=extension.unwrap_or(0);
    for mode in [Mode::Vdg,Mode::Pmode0,Mode::Pmode1,Mode::Pmode2,Mode::Pmode3,Mode::Pmode4,Mode::Sg4,
                 Mode::Sg8,Mode::Sg12,Mode::Sg24]{
        if mode.extended_sg()&&level==Os9Level::Two{continue;}
        if base_mode(mode)||extension>=2||extension==1&&matches!(mode,Mode::Sg12|Mode::Sg24){
            caps=caps.with_mode(mode,can_recolor(mode));
        }
    }
    caps
}
fn graphics(mode:Mode)->VdgGraphics {
    if mode==Mode::Pmode3{VdgGraphics::FourColors}else{VdgGraphics::TwoColors}
}
fn selection(mode:Mode,config:DisplayConfig)->VdgSelection{
    if mode.extended_sg(){VdgSelection::ExtendedSemigraphics{sam:mode.sam_bits()}}
    else{VdgSelection::Packed{pia:mode.pia_bits()|config.css(),sam:mode.sam_bits()}}
}

impl VideoMemory for Os9Display{
    fn mode(&self)->Mode{self.mode}
    fn capabilities(&self)->VideoCapabilities{VideoCapabilities::default().with_mode(self.mode,can_recolor(self.mode))}
    fn memory(&self)->Result<&[u8]>{let a=self.address.ok_or(Error::Closed)?;Ok(unsafe{core::slice::from_raw_parts(a as*const u8,self.mode.bytes())})}
    fn memory_mut(&mut self)->Result<&mut[u8]>{let a=self.address.ok_or(Error::Closed)?;Ok(unsafe{core::slice::from_raw_parts_mut(a as*mut u8,self.mode.bytes())})}
    fn set_color_set(&mut self,set:ColorSet)->Result<()>{
        self.address.ok_or(Error::Closed)?;
        if !can_recolor(self.mode){return Err(Error::Unsupported);}
        let config=DisplayConfig{color_set:set};
        // Invalidate the surface until both driver calls have succeeded.
        let address=self.address.take();
        self.session.set_vdg_graphics(graphics(self.mode),config.css()!=0)?;
        if !base_mode(self.mode){self.session.select_vdg_extension(selection(self.mode,config))?;}
        self.address = address;
        Ok(())
    }
    fn close(&mut self)->Result<()>{
        if self.session.path().is_err(){return self.mappings.release().map_err(Error::from);}
        let mut first=Ok(());
        fn remember(first:&mut Result<()>,next:core::result::Result<(),coco_runtime::io::Error>){if let Err(e)=next{if first.is_ok(){*first=Err(e.into());}}}
        if self.graphics{self.address=None;self.graphics=false;remember(&mut first,self.session.leave_vdg_graphics());}
        else if let Some(address)=self.address.take(){
            let VdgCursor{column:x,row:y}=self.cursor;let offset=y as usize*32+x as usize;
            let byte=unsafe{core::ptr::read_volatile((address as usize+offset)as*const u8)};
            let temporary=if x==0&&y==0{1}else{0};remember(&mut first,self.session.set_vdg_cursor(VdgCursor{column:temporary,row:0}));
            unsafe{core::ptr::write_volatile((address as usize+offset)as*mut u8,byte);}
            remember(&mut first,self.session.set_vdg_cursor(self.cursor));
        }
        remember(&mut first,self.session.set_vdg_cursor_visible(true));remember(&mut first,self.mappings.release());remember(&mut first,self.session.close());first
    }
}
impl Drop for Os9Display{fn drop(&mut self){let _=self.close();}}
