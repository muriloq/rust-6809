//! PT: Vídeo alocado pelo driver, sem acesso a registradores na aplicação.
//! EN: Driver-allocated video without application register access.
use crate::*;
use coco_runtime::{device::{Session,Mappings,stat,word,output,status,coco_console_os9_graphics},fs::File};
pub use coco_runtime::device::Os9Level;
pub struct Os9Display{session:Session,mappings:Mappings,address:Option<u16>,mode:Mode,graphics:bool,cursor:(u16,u16)}
impl Os9Display{
    /// PT: Abre a exibição do modo indicado. EN: Open the requested mode's display.
    /// # Safety
    /// PT: Console VDG exclusivo, inicialmente alfanumérico, sem alocação gráfica
    /// anterior. O nível deve corresponder ao kernel. EN: Exclusive VDG console,
    /// initially alpha, with no prior graphics allocation. Supply the real kernel level.
    pub unsafe fn open(file:File,mode:Mode,level:Os9Level,config:DisplayConfig)->Result<Self>{
        if level==Os9Level::Two&&mode.extended_sg(){return Err(Error::Unsupported);}
        let session=Session::new(file,false)?;let path=session.path()?;let mappings=Mappings::new(level)?;
        let mut this=Self{session,mappings,address:None,mode,graphics:false,cursor:(0,0)};
        if level==Os9Level::Two{output(path,&[27,0x21])?;}
        let alpha=stat(path,false,0x1c,0,0);this.mappings.record()?;let alpha=alpha?;
        let cursor=stat(path,false,0x25,0,0)?;
        this.cursor=(word(&cursor,4).saturating_sub(32).min(31),word(&cursor,6).saturating_sub(32).min(15));
        let needs_companion=!matches!(mode,Mode::Vdg|Mode::Sg4|Mode::Pmode3|Mode::Pmode4);
        if needs_companion{
            let probe=stat(path,false,0xcc,0,0).map_err(|e| match e {
                coco_runtime::io::Error::Os(208)=>Error::Unsupported, other=>Error::Io(other),
            })?;
            let version=word(&probe,6);
            if word(&probe,4)!=0x4354 || version<1 || (version<2&&!matches!(mode,Mode::Sg12|Mode::Sg24)){return Err(Error::Unsupported);}
        }
        output(path,&[5,32])?;
        let address=if matches!(mode,Mode::Vdg|Mode::Sg4){word(&alpha,4)}else{
            this.graphics=true;
            let request=[path,if mode==Mode::Pmode3{1}else{0},if config.css()!=0{4}else{0}];
            status(unsafe{coco_console_os9_graphics(request.as_ptr())})?;
            let graphics=stat(path,false,0x12,0,0);this.mappings.record()?;let graphics=graphics?;
            if needs_companion{
                let selection=if mode.extended_sg(){mode.sam_bits()as u16}else{((mode.pia_bits()|config.css())as u16)<<8|mode.sam_bits()as u16};
                stat(path,true,0xcc,selection,0)?;
            }
            word(&graphics,4)
        };
        if address==0 || (address as usize).checked_add(mode.bytes()).is_none(){return Err(Error::InvalidInput);}
        this.address=Some(address);Ok(this)
    }
}
impl VideoMemory for Os9Display{
    fn mode(&self)->Mode{self.mode}
    fn memory(&self)->Result<&[u8]>{let a=self.address.ok_or(Error::Closed)?;Ok(unsafe{core::slice::from_raw_parts(a as*const u8,self.mode.bytes())})}
    fn memory_mut(&mut self)->Result<&mut[u8]>{let a=self.address.ok_or(Error::Closed)?;Ok(unsafe{core::slice::from_raw_parts_mut(a as*mut u8,self.mode.bytes())})}
    fn set_color_set(&mut self,set:ColorSet)->Result<()>{
        self.address.ok_or(Error::Closed)?;
        if matches!(self.mode,Mode::Vdg|Mode::Sg4)||self.mode.extended_sg(){return Err(Error::Unsupported);}
        let path = self.session.path()?;
        let config = DisplayConfig { color_set: set };
        // A failed call may change the hardware mode before returning an
        // error. Only restore access to the surface after both calls succeed.
        let address = self.address.take();
        let request = [path, if self.mode == Mode::Pmode3 { 1 } else { 0 },
                       if config.css() != 0 { 4 } else { 0 }];
        // SAFETY: The session owns the VDG path. The driver reads three bytes
        // synchronously from this request.
        status(unsafe { coco_console_os9_graphics(request.as_ptr()) })?;
        if !matches!(self.mode, Mode::Pmode3 | Mode::Pmode4) {
            let selection = ((self.mode.pia_bits() | config.css()) as u16) << 8
                | self.mode.sam_bits() as u16;
            stat(path, true, 0xcc, selection, 0)?;
        }
        self.address = address;
        Ok(())
    }
    fn close(&mut self)->Result<()>{
        let path=match self.session.path(){Ok(p)=>p,Err(_)=>return self.mappings.release().map_err(Error::from)};
        let mut first=Ok(());
        fn remember(first:&mut Result<()>,next:core::result::Result<(),coco_runtime::io::Error>){if let Err(e)=next{if first.is_ok(){*first=Err(e.into());}}}
        if self.graphics{self.address=None;self.graphics=false;remember(&mut first,output(path,&[18]));}
        else if let Some(address)=self.address.take(){
            let(x,y)=self.cursor;let offset=y as usize*32+x as usize;
            let byte=unsafe{core::ptr::read_volatile((address as usize+offset)as*const u8)};
            let temporary=if x==0&&y==0{1}else{0};remember(&mut first,output(path,&[2,temporary+32,32]));
            unsafe{core::ptr::write_volatile((address as usize+offset)as*mut u8,byte);}
            remember(&mut first,output(path,&[2,x as u8+32,y as u8+32]));
        }
        remember(&mut first,output(path,&[5,33]));remember(&mut first,self.mappings.release());remember(&mut first,self.session.close());first
    }
}
impl Drop for Os9Display{fn drop(&mut self){let _=self.close();}}
