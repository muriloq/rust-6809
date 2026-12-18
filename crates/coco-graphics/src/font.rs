//! PT: Fontes editáveis ASCII e pt-BR, sem heap. EN: Editable ASCII and pt-BR fonts without a heap.
//! Original fixed-cell ASCII bitmap fonts. Rows are MSB-first, one byte per
//! scanline, glyphs consecutive from `first`. Width/height include spacing.
use super::{Error, Result};

enum Data<'a> { Read(&'a [u8]), Write(&'a mut [u8]) }

#[doc = "PT: Interface pública `Font`; consulte o contrato do módulo e a referência bilíngue.\n\nEN: Public interface `Font`; see the module contract and bilingual reference."]
pub struct Font<'a> { data: Data<'a>, first: u8, width: u8, height: u8 }
impl<'a> Font<'a> {

#[doc = "PT: Constrói o valor; consulte as validações e os efeitos de inicialização no contrato do tipo.\n\nEN: Construct the value; see the type contract for validation and initialization effects."]
pub fn new(data: &'a [u8], first: u8, width: u8, height: u8) -> Result<Self> {
        Self::validate(data.len(), first, width, height)?;
        Ok(Self { data: Data::Read(data), first, width, height })
    }

#[doc = "PT: Empresta dados mutáveis do chamador, validando as métricas da fonte.\n\nEN: Borrow caller-owned mutable data, validating font metrics."]
pub fn from_mut(data: &'a mut [u8], first: u8, width: u8, height: u8) -> Result<Self> {
        Self::validate(data.len(), first, width, height)?;
        Ok(Self { data: Data::Write(data), first, width, height })
    }
    fn validate(len: usize, first: u8, width: u8, height: u8) -> Result<()> {
        if width == 0 || width > 8 || height == 0 || height > 32 || len == 0
            || len % height as usize != 0 || len / height as usize > 256 - first as usize {
            return Err(Error::InvalidInput);
        }
        Ok(())
    }

#[doc = "PT: Operação `width`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `width`; arguments and return follow the signature under the type contract in the library guide."]
pub fn width(&self) -> u8 { self.width }

#[doc = "PT: Operação `height`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `height`; arguments and return follow the signature under the type contract in the library guide."]
pub fn height(&self) -> u8 { self.height }

#[doc = "PT: Operação `first`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `first`; arguments and return follow the signature under the type contract in the library guide."]
pub fn first(&self) -> u8 { self.first }

#[doc = "PT: Operação `data`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `data`; arguments and return follow the signature under the type contract in the library guide."]
pub fn data(&self) -> &[u8] { match &self.data { Data::Read(d) => d, Data::Write(d) => d } }

#[doc = "PT: Operação `data_mut`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `data_mut`; arguments and return follow the signature under the type contract in the library guide."]
pub fn data_mut(&mut self) -> Option<&mut [u8]> { match &mut self.data { Data::Read(_) => None, Data::Write(d) => Some(d) } }

#[doc = "PT: Operação `glyph_count`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `glyph_count`; arguments and return follow the signature under the type contract in the library guide."]
pub fn glyph_count(&self) -> usize { self.data().len() / self.height as usize }

#[doc = "PT: Substitui as linhas de um glifo existente; exige fonte mutável e comprimento igual à altura.\n\nEN: Replace the rows of an existing glyph; requires a mutable font and a length equal to its height."]
pub fn set_glyph(&mut self, glyph: u8, rows: &[u8]) -> Result<()> {
        if glyph < self.first || (glyph - self.first) as usize >= self.glyph_count() || rows.len() != self.height as usize {
            return Err(Error::InvalidInput);
        }
        let offset = (glyph - self.first) as usize * self.height as usize;
        self.data_mut().ok_or(Error::Unsupported)?[offset..offset + rows.len()].copy_from_slice(rows);
        Ok(())
    }

#[doc = "PT: Consulta uma linha MSB do glifo, usando o fallback documentado quando ausente.\n\nEN: Read an MSB glyph row, using the documented fallback when absent."]
pub fn row(&self, glyph: u8, row: u8) -> u8 {
        if row >= self.height { return 0; }
        let glyph = if glyph >= self.first && ((glyph - self.first) as usize) < self.glyph_count() { glyph }
            else if b'?' >= self.first && ((b'?' - self.first) as usize) < self.glyph_count() { b'?' } else { return 0; };
        self.data()[(glyph - self.first) as usize * self.height as usize + row as usize]
    }
}

#[cfg(feature = "fonts")]

const ASCII_5X8: [u8; 768] = [
    0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, // 32
    0x20, 0x20, 0x20, 0x20, 0x20, 0x00, 0x20, 0x00, // 33
    0x50, 0x50, 0x50, 0x00, 0x00, 0x00, 0x00, 0x00, // 34
    0x50, 0xf8, 0x50, 0x50, 0xf8, 0x50, 0x00, 0x00, // 35
    0x20, 0x78, 0xa0, 0x70, 0x28, 0xf0, 0x20, 0x00, // 36
    0xc8, 0xd0, 0x10, 0x20, 0x40, 0x58, 0x98, 0x00, // 37
    0x60, 0x90, 0xa0, 0x40, 0xa8, 0x90, 0x68, 0x00, // 38
    0x20, 0x20, 0x40, 0x00, 0x00, 0x00, 0x00, 0x00, // 39
    0x10, 0x20, 0x40, 0x40, 0x40, 0x20, 0x10, 0x00, // 40
    0x40, 0x20, 0x10, 0x10, 0x10, 0x20, 0x40, 0x00, // 41
    0x00, 0xa8, 0x70, 0xf8, 0x70, 0xa8, 0x00, 0x00, // 42
    0x00, 0x20, 0x20, 0xf8, 0x20, 0x20, 0x00, 0x00, // 43
    0x00, 0x00, 0x00, 0x00, 0x20, 0x20, 0x40, 0x00, // 44
    0x00, 0x00, 0x00, 0xf8, 0x00, 0x00, 0x00, 0x00, // 45
    0x00, 0x00, 0x00, 0x00, 0x00, 0x60, 0x60, 0x00, // 46
    0x08, 0x10, 0x10, 0x20, 0x40, 0x40, 0x80, 0x00, // 47
    0x70, 0x88, 0x98, 0xa8, 0xc8, 0x88, 0x70, 0x00, // 48
    0x20, 0x60, 0xa0, 0x20, 0x20, 0x20, 0xf8, 0x00, // 49
    0x70, 0x88, 0x08, 0x10, 0x20, 0x40, 0xf8, 0x00, // 50
    0xf0, 0x08, 0x08, 0x70, 0x08, 0x08, 0xf0, 0x00, // 51
    0x10, 0x30, 0x50, 0x90, 0xf8, 0x10, 0x10, 0x00, // 52
    0xf8, 0x80, 0x80, 0xf0, 0x08, 0x08, 0xf0, 0x00, // 53
    0x30, 0x40, 0x80, 0xf0, 0x88, 0x88, 0x70, 0x00, // 54
    0xf8, 0x08, 0x10, 0x20, 0x40, 0x40, 0x40, 0x00, // 55
    0x70, 0x88, 0x88, 0x70, 0x88, 0x88, 0x70, 0x00, // 56
    0x70, 0x88, 0x88, 0x78, 0x08, 0x10, 0x60, 0x00, // 57
    0x00, 0x60, 0x60, 0x00, 0x60, 0x60, 0x00, 0x00, // 58
    0x00, 0x60, 0x60, 0x00, 0x20, 0x20, 0x40, 0x00, // 59
    0x08, 0x10, 0x20, 0x40, 0x20, 0x10, 0x08, 0x00, // 60
    0x00, 0x00, 0xf8, 0x00, 0xf8, 0x00, 0x00, 0x00, // 61
    0x80, 0x40, 0x20, 0x10, 0x20, 0x40, 0x80, 0x00, // 62
    0x70, 0x88, 0x08, 0x10, 0x20, 0x00, 0x20, 0x00, // 63
    0x70, 0x88, 0xb8, 0xa8, 0xb8, 0x80, 0x78, 0x00, // 64
    0x70, 0x88, 0x88, 0xf8, 0x88, 0x88, 0x88, 0x00, // 65
    0xf0, 0x88, 0x88, 0xf0, 0x88, 0x88, 0xf0, 0x00, // 66
    0x70, 0x88, 0x80, 0x80, 0x80, 0x88, 0x70, 0x00, // 67
    0xf0, 0x88, 0x88, 0x88, 0x88, 0x88, 0xf0, 0x00, // 68
    0xf8, 0x80, 0x80, 0xf0, 0x80, 0x80, 0xf8, 0x00, // 69
    0xf8, 0x80, 0x80, 0xf0, 0x80, 0x80, 0x80, 0x00, // 70
    0x70, 0x88, 0x80, 0xb8, 0x88, 0x88, 0x78, 0x00, // 71
    0x88, 0x88, 0x88, 0xf8, 0x88, 0x88, 0x88, 0x00, // 72
    0x70, 0x20, 0x20, 0x20, 0x20, 0x20, 0x70, 0x00, // 73
    0x38, 0x10, 0x10, 0x10, 0x10, 0x90, 0x60, 0x00, // 74
    0x88, 0x90, 0xa0, 0xc0, 0xa0, 0x90, 0x88, 0x00, // 75
    0x80, 0x80, 0x80, 0x80, 0x80, 0x80, 0xf8, 0x00, // 76
    0x88, 0xd8, 0xa8, 0xa8, 0x88, 0x88, 0x88, 0x00, // 77
    0x88, 0xc8, 0xc8, 0xa8, 0x98, 0x98, 0x88, 0x00, // 78
    0x70, 0x88, 0x88, 0x88, 0x88, 0x88, 0x70, 0x00, // 79
    0xf0, 0x88, 0x88, 0xf0, 0x80, 0x80, 0x80, 0x00, // 80
    0x70, 0x88, 0x88, 0x88, 0xa8, 0x90, 0x68, 0x00, // 81
    0xf0, 0x88, 0x88, 0xf0, 0xa0, 0x90, 0x88, 0x00, // 82
    0x78, 0x80, 0x80, 0x70, 0x08, 0x08, 0xf0, 0x00, // 83
    0xf8, 0x20, 0x20, 0x20, 0x20, 0x20, 0x20, 0x00, // 84
    0x88, 0x88, 0x88, 0x88, 0x88, 0x88, 0x70, 0x00, // 85
    0x88, 0x88, 0x88, 0x88, 0x88, 0x50, 0x20, 0x00, // 86
    0x88, 0x88, 0x88, 0xa8, 0xa8, 0xd8, 0x88, 0x00, // 87
    0x88, 0x88, 0x50, 0x20, 0x50, 0x88, 0x88, 0x00, // 88
    0x88, 0x88, 0x50, 0x20, 0x20, 0x20, 0x20, 0x00, // 89
    0xf8, 0x08, 0x10, 0x20, 0x40, 0x80, 0xf8, 0x00, // 90
    0x70, 0x40, 0x40, 0x40, 0x40, 0x40, 0x70, 0x00, // 91
    0x80, 0x40, 0x40, 0x20, 0x10, 0x10, 0x08, 0x00, // 92
    0x70, 0x10, 0x10, 0x10, 0x10, 0x10, 0x70, 0x00, // 93
    0x20, 0x50, 0x88, 0x00, 0x00, 0x00, 0x00, 0x00, // 94
    0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0xf8, 0x00, // 95
    0x40, 0x20, 0x10, 0x00, 0x00, 0x00, 0x00, 0x00, // 96
    0x00, 0x00, 0x70, 0x08, 0x78, 0x88, 0x78, 0x00, // 97
    0x80, 0x80, 0xb0, 0xc8, 0x88, 0x88, 0xf0, 0x00, // 98
    0x00, 0x00, 0x70, 0x88, 0x80, 0x88, 0x70, 0x00, // 99
    0x08, 0x08, 0x68, 0x98, 0x88, 0x88, 0x78, 0x00, // 100
    0x00, 0x00, 0x70, 0x88, 0xf8, 0x80, 0x70, 0x00, // 101
    0x30, 0x48, 0x40, 0xe0, 0x40, 0x40, 0x40, 0x00, // 102
    0x00, 0x78, 0x88, 0x88, 0x78, 0x08, 0x70, 0x00, // 103
    0x80, 0x80, 0xb0, 0xc8, 0x88, 0x88, 0x88, 0x00, // 104
    0x20, 0x00, 0x60, 0x20, 0x20, 0x20, 0x70, 0x00, // 105
    0x10, 0x00, 0x30, 0x10, 0x10, 0x90, 0x60, 0x00, // 106
    0x80, 0x80, 0x90, 0xa0, 0xc0, 0xa0, 0x90, 0x00, // 107
    0x60, 0x20, 0x20, 0x20, 0x20, 0x20, 0x70, 0x00, // 108
    0x00, 0x00, 0xd0, 0xa8, 0xa8, 0xa8, 0xa8, 0x00, // 109
    0x00, 0x00, 0xb0, 0xc8, 0x88, 0x88, 0x88, 0x00, // 110
    0x00, 0x00, 0x70, 0x88, 0x88, 0x88, 0x70, 0x00, // 111
    0x00, 0x00, 0xf0, 0x88, 0xf0, 0x80, 0x80, 0x00, // 112
    0x00, 0x00, 0x78, 0x88, 0x78, 0x08, 0x08, 0x00, // 113
    0x00, 0x00, 0xb0, 0xc8, 0x80, 0x80, 0x80, 0x00, // 114
    0x00, 0x00, 0x78, 0x80, 0x70, 0x08, 0xf0, 0x00, // 115
    0x40, 0x40, 0xe0, 0x40, 0x40, 0x48, 0x30, 0x00, // 116
    0x00, 0x00, 0x88, 0x88, 0x88, 0x98, 0x68, 0x00, // 117
    0x00, 0x00, 0x88, 0x88, 0x88, 0x50, 0x20, 0x00, // 118
    0x00, 0x00, 0x88, 0x88, 0xa8, 0xa8, 0x50, 0x00, // 119
    0x00, 0x00, 0x88, 0x50, 0x20, 0x50, 0x88, 0x00, // 120
    0x00, 0x00, 0x88, 0x88, 0x78, 0x08, 0x70, 0x00, // 121
    0x00, 0x00, 0xf8, 0x10, 0x20, 0x40, 0xf8, 0x00, // 122
    0x18, 0x20, 0x20, 0xc0, 0x20, 0x20, 0x18, 0x00, // 123
    0x20, 0x20, 0x20, 0x20, 0x20, 0x20, 0x20, 0x00, // 124
    0xc0, 0x20, 0x20, 0x18, 0x20, 0x20, 0xc0, 0x00, // 125
    0x00, 0x00, 0x48, 0xb0, 0x00, 0x00, 0x00, 0x00, // 126
    0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, // 127
];

/// PT: Primeiro código e quantidade de glifos dos presets. EN: Preset first code and glyph count.
#[cfg(feature="fonts")]
pub const FONT_FIRST:u8=32;
#[cfg(feature="fonts")]
pub const FONT_GLYPHS:usize=224;

#[cfg(feature="fonts")]
const fn accented(code:u8)->(u8,u8){
    // Marks: 1 grave, 2 acute, 3 circumflex, 4 tilde, 5 diaeresis, 6 cedilla.
    match code {
        192=>(b'A',1),193=>(b'A',2),194=>(b'A',3),195=>(b'A',4),196=>(b'A',5),199=>(b'C',6),
        200=>(b'E',1),201=>(b'E',2),202=>(b'E',3),203=>(b'E',5),
        204=>(b'I',1),205=>(b'I',2),206=>(b'I',3),207=>(b'I',5),209=>(b'N',4),
        210=>(b'O',1),211=>(b'O',2),212=>(b'O',3),213=>(b'O',4),214=>(b'O',5),
        217=>(b'U',1),218=>(b'U',2),219=>(b'U',3),220=>(b'U',5),221=>(b'Y',2),
        224=>(b'a',1),225=>(b'a',2),226=>(b'a',3),227=>(b'a',4),228=>(b'a',5),231=>(b'c',6),
        232=>(b'e',1),233=>(b'e',2),234=>(b'e',3),235=>(b'e',5),
        236=>(b'i',1),237=>(b'i',2),238=>(b'i',3),239=>(b'i',5),241=>(b'n',4),
        242=>(b'o',1),243=>(b'o',2),244=>(b'o',3),245=>(b'o',4),246=>(b'o',5),
        249=>(b'u',1),250=>(b'u',2),251=>(b'u',3),252=>(b'u',5),253=>(b'y',2),255=>(b'y',5),
        _=>(b'?',0),
    }
}
#[cfg(feature="fonts")]
const fn latin1_5x8()->[u8;1792]{
    let mut out=[0;1792];let mut code=32usize;
    while code<256 {
        let dest=(code-32)*8;
        if code<128 {let mut y=0;while y<8{out[dest+y]=ASCII_5X8[dest+y];y+=1;}}
        else if code!=160 {
            let(base,mark)=accented(code as u8);let source=(base as usize-32)*8;
            if mark==0 {let mut y=0;while y<8{out[dest+y]=ASCII_5X8[source+y];y+=1;}}
            else if mark==6 {
                // Separate capital/x-height bodies, leaving room for the tail.
                let body=if base==b'C'{[0x70,0x88,0x80,0x80,0x88,0x70]}else{[0,0,0x70,0x80,0x88,0x70]};
                let mut y=0;while y<6{out[dest+y]=body[y];y+=1;}
                out[dest+6]=0x20;out[dest+7]=0x40;
            }else{
                if base>=b'a' {
                    // Lowercase x-height already leaves two rows for accents.
                    let mut y=2;while y<7{out[dest+y]=ASCII_5X8[source+y];y+=1;}
                }else{
                    let body=match base{
                        b'A'=>[0x70,0x88,0xf8,0x88,0x88],b'E'=>[0xf8,0x80,0xf0,0x80,0xf8],
                        b'I'=>[0x70,0x20,0x20,0x20,0x70],b'O'=>[0x70,0x88,0x88,0x88,0x70],
                        b'U'=>[0x88,0x88,0x88,0x88,0x70],b'N'=>[0x88,0xc8,0xa8,0x98,0x88],
                        _=>[0x88,0x50,0x20,0x20,0x20],
                    };
                    let mut y=0;while y<5{out[dest+2+y]=body[y];y+=1;}
                }
                let(top,next)=match mark{1=>(0x40,0x20),2=>(0x10,0x20),3=>(0x20,0x50),4=>(0x50,0xa0),_=>(0x50,0)};
                out[dest]=top;out[dest+1]=next;
            }
        }
        code+=1;
    }out
}
/// PT: 5×8, ASCII/minúsculas e acentuação pt-BR nos códigos Latin-1 de 32 a 255.
/// EN: 5×8, ASCII/lowercase and pt-BR accents in Latin-1 slots 32 through 255.
/// Unsupported extended characters use `?`; U+00A0 is a blank. Data is editable
/// by copying it into caller RAM and constructing Font::from_mut.
#[cfg(feature="fonts")]
pub static FONT_5X8:[u8;1792]=latin1_5x8();

#[cfg(feature = "fonts")]
const fn resize<const N: usize>(width: usize, height: usize) -> [u8; N] {
    let mut out = [0; N];
    let ink = if width >= 5 { 5 } else { width };
    let shift = if width == 8 { 1 } else { 0 };
    let mut glyph = 0;
    while glyph < 224 {
        let mut y = 0;
        while y < height {
            let sy = y * 8 / height;
            let end_y=if height<8{((y+1)*8+height-1)/height}else{sy+1};
            let mut x = 0;
            while x < ink {
                let sx = x * 5 / ink;
                let end_x=if ink<5{((x+1)*5+ink-1)/ink}else{sx+1};
                // Area coverage retains accent/tail pixels when reducing a glyph.
                let mut yy=sy;let mut on=false;
                while yy<end_y{let mut xx=sx;while xx<end_x{on|=FONT_5X8[glyph*8+yy]&(0x80>>xx)!=0;xx+=1;}yy+=1;}
                if on {out[glyph * height + y] |= 0x80 >> (x + shift);}
                x += 1;
            }
            y += 1;
        }
        glyph += 1;
    }
    out
}
#[cfg(feature = "fonts")]

#[doc = "PT: Interface pública `FONT_6X8`; consulte o contrato do módulo e a referência bilíngue.\n\nEN: Public interface `FONT_6X8`; see the module contract and bilingual reference."]
pub static FONT_6X8: [u8; 1792] = resize::<1792>(6, 8);
#[cfg(feature = "fonts")]

#[doc = "PT: Interface pública `FONT_8X8`; consulte o contrato do módulo e a referência bilíngue.\n\nEN: Public interface `FONT_8X8`; see the module contract and bilingual reference."]
pub static FONT_8X8: [u8; 1792] = resize::<1792>(8, 8);
/// Compact PMODE 3 preset; custom 4-pixel fonts may improve legibility.
#[cfg(feature = "fonts")]

#[doc = "PT: Interface pública `FONT_4X8`; consulte o contrato do módulo e a referência bilíngue.\n\nEN: Public interface `FONT_4X8`; see the module contract and bilingual reference."]
pub static FONT_4X8: [u8; 1792] = resize::<1792>(4, 8);
/// Deliberately coarse SG bitmap preset; native VDG glyphs are more legible.
#[cfg(feature = "fonts")]

#[doc = "PT: Interface pública `FONT_2X6`; consulte o contrato do módulo e a referência bilíngue.\n\nEN: Public interface `FONT_2X6`; see the module contract and bilingual reference."]
pub static FONT_2X6: [u8; 1344] = resize::<1344>(2, 6);
#[cfg(feature = "fonts")]

#[doc = "PT: Interface pública `FONT_5X12`; consulte o contrato do módulo e a referência bilíngue.\n\nEN: Public interface `FONT_5X12`; see the module contract and bilingual reference."]
pub static FONT_5X12: [u8; 2688] = resize::<2688>(5, 12);
#[cfg(feature = "fonts")]

#[doc = "PT: Interface pública `FONT_6X12`; consulte o contrato do módulo e a referência bilíngue.\n\nEN: Public interface `FONT_6X12`; see the module contract and bilingual reference."]
pub static FONT_6X12: [u8; 2688] = resize::<2688>(6, 12);
#[cfg(feature = "fonts")]

#[doc = "PT: Interface pública `FONT_8X12`; consulte o contrato do módulo e a referência bilíngue.\n\nEN: Public interface `FONT_8X12`; see the module contract and bilingual reference."]
pub static FONT_8X12: [u8; 2688] = resize::<2688>(8, 12);
#[cfg(feature = "fonts")]

#[doc = "PT: Interface pública `FONT_4X12`; consulte o contrato do módulo e a referência bilíngue.\n\nEN: Public interface `FONT_4X12`; see the module contract and bilingual reference."]
pub static FONT_4X12: [u8; 2688] = resize::<2688>(4, 12);
