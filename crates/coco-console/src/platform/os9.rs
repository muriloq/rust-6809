use crate::{Error,Input,Result};
use coco_runtime::{fs::File,device::{Session,Mappings,Os9Level,stat,word,output}};

#[doc = "PT: Interface pública `Os9Input`; consulte o contrato do módulo e a referência bilíngue.\n\nEN: Public interface `Os9Input`; see the module contract and bilingual reference."]
pub struct Os9Input { session: Session }
impl Os9Input {
    /// # Safety
    /// Own this keyboard path exclusively, including other inherited/duplicated
    /// readers. The file must refer to an SCF console, not a regular file/pipe.

#[doc = "PT: Adquire o recurso sob o contrato de exclusividade e estado inicial descrito no tipo.\n\nEN: Acquire the resource under the exclusivity and initial-state contract described by its type."]
pub unsafe fn claim(file: File) -> Result<Self> { Ok(Self { session: Session::new(file, true)? }) }

#[doc = "PT: Consulta prontidão; não é teste de EOF e pode ser indisponível no transporte.\n\nEN: Query readiness; this is not an EOF test and may be unsupported by the transport."]
pub fn input_ready(&self) -> Result<bool> {
        coco_runtime::os9::input_ready(self.session.path()?).map_err(|e| Error::Io(coco_runtime::io::Error::Os(e as i16)))
    }
}
impl Input for Os9Input {
    fn input_ready(&mut self) -> Result<bool> { Os9Input::input_ready(self) }
    fn try_read_byte(&mut self) -> Result<Option<u8>> {
        if !self.input_ready()? { return Ok(None); }
        let mut byte = [0];
        match self.session.read(&mut byte) {
            Ok(0) | Err(coco_runtime::io::Error::Os(211)) => Err(Error::UnexpectedEof),
            Ok(_) => Ok(Some(byte[0])), Err(e) => Err(e.into()),
        }
    }
    fn idle(&mut self) -> Result<()> {
        self.session.path()?;
        let _ = coco_runtime::os9::sleep_ticks(1);
        Ok(())
    }
    fn close(&mut self) -> Result<()> { self.session.close().map_err(Error::from) }
}


/// PT: Memória VDG nativa; não depende de coco-video. EN: Native VDG memory without coco-video.
pub struct Os9TextScreen{session:Session,mappings:Mappings,address:Option<u16>,cursor:(u16,u16)}
impl Os9TextScreen{
    /// # Safety
    /// PT: Console VDG exclusivo, inicialmente alfanumérico; nível real do kernel.
    /// EN: Exclusive VDG console, initially alpha; actual kernel level.
    pub unsafe fn claim(file:File,level:Os9Level)->Result<Self>{
        let session=Session::new(file,false)?;let path=session.path()?;
        let mappings=Mappings::new(level)?;
        let mut this=Self{session,mappings,address:None,cursor:(0,0)};
        if level==Os9Level::Two{output(path,&[27,0x21])?;}
        let alpha=stat(path,false,0x1c,0,0);this.mappings.record()?;let alpha=alpha?;
        let a=word(&alpha,4);if a==0||(a as usize).checked_add(512).is_none(){return Err(Error::InvalidInput);}
        let cursor=stat(path,false,0x25,0,0)?;
        this.cursor=(word(&cursor,4).saturating_sub(32).min(31),word(&cursor,6).saturating_sub(32).min(15));
        output(path,&[5,32])?;this.address=Some(a);Ok(this)
    }
}
impl crate::native::TextMemory for Os9TextScreen{
    fn bytes(&self)->Result<&[u8]>{let a=self.address.ok_or(Error::Closed)?;Ok(unsafe{core::slice::from_raw_parts(a as*const u8,512)})}
    fn bytes_mut(&mut self)->Result<&mut[u8]>{let a=self.address.ok_or(Error::Closed)?;Ok(unsafe{core::slice::from_raw_parts_mut(a as*mut u8,512)})}
    fn close(&mut self)->Result<()>{
        let path=match self.session.path(){Ok(p)=>p,Err(_)=>return self.mappings.release().map_err(Error::from)};
        let mut first=Ok(());
        fn remember(r:&mut Result<()>,n:core::result::Result<(),coco_runtime::io::Error>){if let Err(e)=n{if r.is_ok(){*r=Err(e.into());}}}
        if let Some(address)=self.address.take(){
            let(x,y)=self.cursor;let offset=y as usize*32+x as usize;
            let byte=unsafe{core::ptr::read_volatile((address as usize+offset)as*const u8)};
            remember(&mut first,output(path,&[2,if x==0&&y==0{33}else{32},32]));
            unsafe{core::ptr::write_volatile((address as usize+offset)as*mut u8,byte);}
            remember(&mut first,output(path,&[2,x as u8+32,y as u8+32]));
        }
        remember(&mut first,output(path,&[5,33]));remember(&mut first,self.mappings.release());remember(&mut first,self.session.close());first
    }
}
impl Drop for Os9TextScreen{fn drop(&mut self){let _=<Self as crate::native::TextMemory>::close(self);}}
