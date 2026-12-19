//! PT: Geometria física e cores lógicas. EN: Physical geometry and logical colors.
mod sealed { pub trait Sealed {} }
/// PT: Bit apagado/aceso. EN: Off/on bitmap bit.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum BinaryColor { Off, On }
/// PT: Índice validado 0..3. EN: Validated index in 0..3.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Index2(u8);
impl Index2 {
    /// PT: Valida o índice. EN: Validate an index.
    pub const fn new(value: u8) -> Option<Self> { if value < 4 { Some(Self(value)) } else { None } }
    /// PT: Valor do índice. EN: Index value.
    pub const fn value(self) -> u8 { self.0 }
}
/// PT: Códigos nativos SG. EN: Native SG color codes.
#[repr(u8)]
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Ink { Green, Yellow, Blue, Red, Buff, Cyan, Magenta, Orange }
impl Ink {
    /// PT: Decodifica 0..7. EN: Decode 0..7.
    pub const fn new(n: u8) -> Option<Self> { match n {0=>Some(Self::Green),1=>Some(Self::Yellow),2=>Some(Self::Blue),3=>Some(Self::Red),4=>Some(Self::Buff),5=>Some(Self::Cyan),6=>Some(Self::Magenta),7=>Some(Self::Orange),_=>None} }
}
/// PT: Preto ou tinta SG. EN: Black or SG ink.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum SgColor { Black, Ink(Ink) }
/// PT: Conversão interna de cores tipadas. EN: Internal typed-color encoding.
pub trait ModeColor: Copy { fn code(self) -> u8; fn from_code(code: u8) -> Self; }
impl ModeColor for BinaryColor { fn code(self)->u8{self as u8} fn from_code(n:u8)->Self{if n==0{Self::Off}else{Self::On}} }
impl ModeColor for Index2 { fn code(self)->u8{self.0} fn from_code(n:u8)->Self{Self(n&3)} }
impl ModeColor for SgColor { fn code(self)->u8{match self{Self::Black=>0,Self::Ink(i)=>8|i as u8}} fn from_code(n:u8)->Self{if n&8==0{Self::Black}else{Self::Ink(Ink::new(n&7).unwrap())}} }
/// PT: Identificação física, incluindo texto VDG. EN: Physical ID, including VDG text.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Mode { Vdg, Pmode0, Pmode1, Pmode2, Pmode3, Pmode4, Sg4, Sg8, Sg12, Sg24 }
impl Mode {
    /// PT: Resolução nativa; VDG representa a área de saída. EN: Native resolution; VDG denotes output area.
    pub const fn pixels(self)->(u16,u16){match self{Self::Pmode0|Self::Pmode1=>(128,96),Self::Pmode2|Self::Pmode3=>(128,192),Self::Vdg|Self::Pmode4=>(256,192),Self::Sg4=>(64,32),Self::Sg8=>(64,64),Self::Sg12=>(64,96),Self::Sg24=>(64,192)}}
    /// PT: Bytes físicos. EN: Physical byte count.
    pub const fn bytes(self)->usize{match self{Self::Vdg|Self::Sg4=>512,Self::Pmode0=>1536,Self::Sg8=>2048,Self::Pmode1|Self::Pmode2|Self::Sg12=>3072,_=>6144}}
    /// PT: Seleção SAM V2..V0. EN: SAM V2..V0 selection.
    pub const fn sam_bits(self)->u8{match self{Self::Vdg|Self::Sg4=>0,Self::Sg8=>2,Self::Pmode0=>3,Self::Pmode1|Self::Sg12=>4,Self::Pmode2=>5,_=>6}}
    /// PT: AG/GM no PIA; CSS separado. EN: PIA AG/GM; CSS is separate.
    pub const fn pia_bits(self)->u8{match self{Self::Pmode0=>0xb0,Self::Pmode1=>0xc0,Self::Pmode2=>0xd0,Self::Pmode3=>0xe0,Self::Pmode4=>0xf0,_=>0}}
    /// PT: Semigráfico estendido. EN: Extended semigraphics.
    pub const fn extended_sg(self)->bool{matches!(self,Self::Sg8|Self::Sg12|Self::Sg24)}
    /// PT: Linhas de fetch por glifo VDG. EN: Fetch rows per VDG glyph.
    pub const fn text_repeats(self)->usize{match self{Self::Sg8=>4,Self::Sg12=>6,Self::Sg24=>12,_=>1}}
}
/// PT: Geometria dos pixels em pontos VDG; não inclui escala do emulador.
/// EN: Pixel geometry in VDG dots; excludes emulator output scaling.
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
pub struct PixelGeometry{width:u16,height:u16}
impl PixelGeometry{
    /// PT: Resolução nativa do modo. EN: Native mode resolution.
    pub(crate) const fn new(width:u16,height:u16)->Self{Self{width,height}}
    /// PT: Consulta um modo físico. EN: Query a physical mode.
    pub const fn for_mode(mode:Mode)->Self{let(w,h)=mode.pixels();Self::new(w,h)}
    /// PT: Dimensões nativas. EN: Native dimensions.
    pub const fn native_size(self)->(u16,u16){(self.width,self.height)}
    /// PT: Largura/altura de um pixel em pontos da referência 256×192.
    /// EN: Pixel width/height in 256×192 reference dots.
    pub const fn pixel_dots(self)->(u16,u16){(256/self.width,192/self.height)}
    /// PT: Pixels nativos quadrados. EN: Square native pixels.
    pub const fn is_square(self)->bool{self.width*3==self.height*4}
    /// PT: Coordenadas nativas se quadradas, senão referência 256×192.
    /// EN: Native coordinates if square, otherwise 256×192 reference space.
    pub const fn logical_size(self)->(u16,u16){if self.is_square(){(self.width,self.height)}else{(256,192)}}
    /// PT: Repetições inteiras mínimas para pontos de fonte quadrados.
    /// EN: Minimum integer repetitions giving square font dots.
    pub const fn square_dot_scale(self)->(u8,u8){let(dx,dy)=self.pixel_dots();let(mut a,mut b)=(dx,dy);while b!=0{let r=a%b;a=b;b=r;}((dy/a)as u8,(dx/a)as u8)}
}
/// PT: Modo selado, com kernel escolhido na compilação. EN: Sealed mode, selecting a kernel at compile time.
pub trait VideoMode: sealed::Sealed {
    type Color: ModeColor;
    /// PT: Geometria física compartilhada por desenho e fontes. EN: Physical geometry shared by primitives and fonts.
    const GEOMETRY:PixelGeometry=PixelGeometry::new(Self::WIDTH,Self::HEIGHT);
    const WIDTH:u16; const HEIGHT:u16; const BUFFER_BYTES:usize; const MODE:Mode;
    #[doc(hidden)] const KIND:u8;
}
/// PT: Modo bitmap independente por pixel. EN: Bitmap with independent pixels.
pub trait BitmapMode: VideoMode {}
/// PT: Modo de atributos compartilhados. EN: Shared-attribute mode.
pub trait Semigraphics: VideoMode<Color=SgColor> { const GROUP_HEIGHT:u16; }
/// PT: Modo SG com um par por byte. EN: SG mode with one pair per byte.
pub trait ExtendedSemigraphics: Semigraphics {}
macro_rules! bitmap {($n:ident,$c:ty,$w:expr,$h:expr,$b:expr,$k:expr)=>{
    #[doc=concat!("PT: Marcador ",stringify!($n),". EN: ",stringify!($n)," mode marker.")]
    pub struct $n;
    impl sealed::Sealed for $n{} impl VideoMode for $n{type Color=$c;const WIDTH:u16=$w;const HEIGHT:u16=$h;const BUFFER_BYTES:usize=$b;const MODE:Mode=Mode::$n;const KIND:u8=$k;} impl BitmapMode for $n{}
};}
bitmap!(Pmode0,BinaryColor,128,96,1536,0); bitmap!(Pmode1,Index2,128,96,3072,1);
bitmap!(Pmode2,BinaryColor,128,192,3072,0); bitmap!(Pmode3,Index2,128,192,6144,1);
bitmap!(Pmode4,BinaryColor,256,192,6144,0);
macro_rules! sg {($n:ident,$h:expr,$b:expr,$k:expr,$gh:expr)=>{
    #[doc=concat!("PT: Marcador ",stringify!($n),". EN: ",stringify!($n)," mode marker.")]
    pub struct $n; impl sealed::Sealed for $n{} impl VideoMode for $n{type Color=SgColor;const WIDTH:u16=64;const HEIGHT:u16=$h;const BUFFER_BYTES:usize=$b;const MODE:Mode=Mode::$n;const KIND:u8=$k;} impl Semigraphics for $n{const GROUP_HEIGHT:u16=$gh;}
};}
sg!(Sg4,32,512,2,2);sg!(Sg8,64,2048,3,1);sg!(Sg12,96,3072,3,1);sg!(Sg24,192,6144,3,1);
impl ExtendedSemigraphics for Sg8{} impl ExtendedSemigraphics for Sg12{} impl ExtendedSemigraphics for Sg24{}
