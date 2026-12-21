//! PT: Posse de caminhos SCF e mapeamentos OS-9, sem gráficos.
//! EN: OS-9 SCF path and mapping ownership without graphics.
use crate::{fs::File,io::{Error,Result}};
use core::marker::PhantomData;
unsafe extern "C" {
    fn coco_console_os9_stat(packet: *mut u8) -> u16;
    fn coco_console_os9_options(packet: *mut u8) -> u16;
    fn coco_console_os9_process(packet: *mut u8) -> u16;
    fn coco_console_os9_unmap(address: u16) -> u16;
    pub fn coco_console_os9_graphics(packet: *const u8) -> u16;
}
#[derive(Clone, Copy, Debug, PartialEq, Eq)]

#[doc = "PT: Interface pública `Os9Level`; consulte o contrato do módulo e a referência bilíngue.\n\nEN: Public interface `Os9Level`; see the module contract and bilingual reference."]
pub enum Os9Level { One, Two }

/// The driver screen requested through GetStat.
#[derive(Clone,Copy)]
pub enum VdgScreen { Alpha, Graphics }

/// The color depth accepted by the VDG driver's graphics request.
#[derive(Clone,Copy)]
pub enum VdgGraphics { TwoColors, FourColors }

/// A driver extension mode selection, in SAM/PIA terms.
#[derive(Clone,Copy)]
pub enum VdgSelection {
    ExtendedSemigraphics { sam: u8 },
    Packed { pia: u8, sam: u8 },
}

#[derive(Clone,Copy)]
pub struct VdgCursor { pub column: u8, pub row: u8 }

/// Probe the companion driver without changing the display mode.
pub fn vdg_extension(file:&File)->Result<Option<u16>> {
    let path=u8::try_from(file.as_raw_fd()).map_err(|_|Error::InvalidInput)?;
    match stat(path,false,0xcc,0,0) {
        Ok(reply) if word(&reply,4)==0x4354=>Ok(Some(word(&reply,6))),
        Ok(_)|Err(Error::Os(208))=>Ok(None),
        Err(error)=>Err(error),
    }
}

// Level 2's documented process-descriptor DAT image starts at $40. Obtain a
// copy through F$GPrDsc, never by reading hardware or a kernel address.
fn dat_image() -> Result<[u16; 8]> {
    let mut process = [0; 512];
    status(unsafe { coco_console_os9_process(process.as_mut_ptr()) })?;
    let mut image = [0; 8];
    for (i, block) in image.iter_mut().enumerate() { *block = word(&process, 0x40 + i * 2); }
    Ok(image)
}

#[doc = "PT: Interface pública `Mappings`; consulte o contrato do módulo e a referência bilíngue.\n\nEN: Public interface `Mappings`; see the module contract and bilingual reference."]
pub struct Mappings { before: Option<[u16; 8]>, owned: u8 }
impl Mappings {

#[doc = "PT: Constrói o valor; consulte as validações e os efeitos de inicialização no contrato do tipo.\n\nEN: Construct the value; see the type contract for validation and initialization effects."]
pub fn new(level: Os9Level) -> Result<Self> {
        Ok(Self { before: if level == Os9Level::Two { Some(dat_image()?) } else { None }, owned: 0 })
    }

#[doc = "PT: Operação `record`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `record`; arguments and return follow the signature under the type contract in the library guide."]
pub fn record(&mut self) -> Result<()> {
        if let Some(before) = self.before {
            let after = dat_image()?;
            for i in 0..8 {
                // DAT.Free is $333E; allocated entries are physical bank IDs.
                if before[i] == 0x333e && after[i] != before[i] { self.owned |= 1 << i; }
            }
        }
        Ok(())
    }

    /// Acquire a screen from the SCF driver and record its DAT allocations
    /// even when the driver reports failure.
    ///
    /// # Safety
    /// The caller owns the VDG session and no other DAT allocations may occur
    /// between constructing this tracker, acquiring screens and recording.
    pub unsafe fn acquire_screen(&mut self,session:&Session,screen:VdgScreen)->Result<u16>{
        let code=match screen{VdgScreen::Alpha=>0x1c,VdgScreen::Graphics=>0x12};
        let result=stat(session.path()?,false,code,0,0);
        self.record()?;
        Ok(word(&result?,4))
    }

#[doc = "PT: Operação `release`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `release`; arguments and return follow the signature under the type contract in the library guide."]
pub fn release(&mut self) -> Result<()> {
        let mut result = Ok(());
        for i in 0..8 {
            if self.owned & (1 << i) != 0 {
                match status(unsafe { coco_console_os9_unmap((i as u16) << 13) }) {
                    Ok(()) => self.owned &= !(1 << i),
                    Err(e) => if result.is_ok() { result = Err(e); },
                }
            }
        }
        result
    }
}

#[doc = "PT: Operação `status`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `status`; arguments and return follow the signature under the type contract in the library guide."]
pub fn status(code: u16) -> Result<()> {
    if code == 0 { Ok(()) } else { Err(Error::Os(code as i16)) }
}

#[doc = "PT: Operação `stat`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `stat`; arguments and return follow the signature under the type contract in the library guide."]
pub fn stat(path: u8, set: bool, code: u8, x: u16, y: u16) -> Result<[u8; 8]> {
    let mut p = [path, set as u8, code, 0, (x >> 8) as u8, x as u8, (y >> 8) as u8, y as u8];
    status(unsafe { coco_console_os9_stat(p.as_mut_ptr()) })?; Ok(p)
}

#[doc = "PT: Operação `word`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `word`; arguments and return follow the signature under the type contract in the library guide."]
pub fn word(p: &[u8], i: usize) -> u16 { u16::from_be_bytes([p[i], p[i + 1]]) }

#[doc = "PT: Operação `output`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `output`; arguments and return follow the signature under the type contract in the library guide."]
pub fn output(path: u8, mut bytes: &[u8]) -> Result<()> {
    while !bytes.is_empty() {
        let n = crate::io::native::write(path as i16, bytes)?;
        if n == 0 { return Err(Error::WriteZero); }
        bytes = &bytes[n..];
    }
    Ok(())
}

/// Own an SCF path and restore its complete option packet before closing it.

#[doc = "PT: Interface pública `Session`; consulte o contrato do módulo e a referência bilíngue.\n\nEN: Public interface `Session`; see the module contract and bilingual reference."]
pub struct Session { file: Option<File>, saved: [u8; 34], _local: PhantomData<*mut ()> }
impl Session {

#[doc = "PT: Constrói o valor; consulte as validações e os efeitos de inicialização no contrato do tipo.\n\nEN: Construct the value; see the type contract for validation and initialization effects."]
pub fn new(file: File, raw_input: bool) -> Result<Self> {
        let mut saved = [0; 34]; saved[0] = file.fd as u8;
        status(unsafe { coco_console_os9_options(saved.as_mut_ptr()) })?;
        if saved[2] != 0 { return Err(Error::Unsupported); } // SCF device type
        let mut this = Self { file: Some(file), saved, _local: PhantomData };
        let mut options = this.saved;
        options[1] = 1;
        // Disable echo, automatic LF and page pause on this path only.
        for index in [4, 5, 7] { options[2 + index] = 0; }
        if raw_input {
            // Preserve NUL bytes and control keys through I$Read. ReadLn editing
            // remains separate; do not repurpose its end-of-record character.
            for index in [1, 15, 16, 17, 24, 25] { options[2 + index] = 0; }
        }
        if let Err(e) = status(unsafe { coco_console_os9_options(options.as_mut_ptr()) }) {
            let _ = this.restore(); return Err(e);
        }
        Ok(this)
    }

#[doc = "PT: Operação `path`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `path`; arguments and return follow the signature under the type contract in the library guide."]
pub fn path(&self) -> Result<u8> { self.file.as_ref().map(|f| f.fd as u8).ok_or(Error::Closed) }

#[doc = "PT: Operação `restore`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `restore`; arguments and return follow the signature under the type contract in the library guide."]
pub fn restore(&mut self) -> Result<()> {
        if self.file.is_some() {
            let mut p = self.saved; p[1] = 1;
            status(unsafe { coco_console_os9_options(p.as_mut_ptr()) })?;
        }
        Ok(())
    }

#[doc = "PT: Encerra explicitamente e retorna falhas de liberação; prefira isto a depender de drop.\n\nEN: Close explicitly and report cleanup failures; prefer this to relying on drop."]
pub fn close(&mut self) -> Result<()> {
        let result = self.restore();
        let closed = if let Some(file) = self.file.take() { file.close().map_err(Error::from) } else { Ok(()) };
        result.and(closed)
    }
}
impl Drop for Session { fn drop(&mut self) { let _ = self.close(); } }


impl Session {
    /// PT: Leitura binária do caminho. EN: Binary path read.
    pub fn read(&mut self, bytes:&mut[u8])->Result<usize>{crate::io::native::read(self.path()? as i16,bytes)}
}

impl Session {
    pub fn prepare_vdg(&self,level:Os9Level)->Result<()> {
        if level==Os9Level::Two { output(self.path()?,&[27,0x21])?; }
        Ok(())
    }

    pub fn vdg_extension(&self)->Result<Option<u16>> {
        vdg_extension(self.file.as_ref().ok_or(Error::Closed)?)
    }

    pub fn vdg_cursor(&self)->Result<VdgCursor> {
        let cursor=stat(self.path()?,false,0x25,0,0)?;
        Ok(VdgCursor {
            column:word(&cursor,4).saturating_sub(32).min(31) as u8,
            row:word(&cursor,6).saturating_sub(32).min(15) as u8,
        })
    }

    pub fn set_vdg_cursor(&self,cursor:VdgCursor)->Result<()> {
        if cursor.column>=32||cursor.row>=16{return Err(Error::InvalidInput);}
        output(self.path()?,&[2,cursor.column+32,cursor.row+32])
    }

    pub fn set_vdg_cursor_visible(&self,visible:bool)->Result<()> {
        output(self.path()?,&[5,32+visible as u8])
    }

    pub fn set_vdg_graphics(&self,mode:VdgGraphics,alternate:bool)->Result<()> {
        let request=[self.path()?,matches!(mode,VdgGraphics::FourColors) as u8,if alternate{4}else{0}];
        status(unsafe{coco_console_os9_graphics(request.as_ptr())})
    }

    pub fn select_vdg_extension(&self,mode:VdgSelection)->Result<()> {
        let value=match mode {
            VdgSelection::ExtendedSemigraphics{sam} if sam<=7=>sam as u16,
            VdgSelection::Packed{pia,sam} if sam<=7=>((pia as u16)<<8)|sam as u16,
            _=>return Err(Error::InvalidInput),
        };
        stat(self.path()?,true,0xcc,value,0)?;
        Ok(())
    }

    pub fn leave_vdg_graphics(&self)->Result<()> { output(self.path()?,&[18]) }
}
