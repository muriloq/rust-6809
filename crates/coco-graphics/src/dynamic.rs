//! PT: Seleção de modo em execução, com despacho por operação.
//! EN: Runtime mode selection with dispatch once per operation.
use crate::*;
/// PT: Cor lógica marcada; incompatibilidades são erros. EN: Tagged logical color; mismatches are errors.
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
pub enum DynamicColor{Binary(BinaryColor),Indexed(Index2),Semigraphics(SgColor)}
impl DynamicColor{
 fn convert<M:VideoMode>(self)->Result<M::Color>{let n=match(self,M::KIND){(Self::Binary(c),0)=>c.code(),(Self::Indexed(c),1)=>c.code(),(Self::Semigraphics(c),2|3)=>c.code(),_=>return Err(Error::ColorMismatch)};Ok(M::Color::from_code(n))}
}
/// PT: Superfície escolhida em execução. EN: Runtime-selected surface.
pub enum AnySurface<'a>{
    Pmode0(Surface<'a,Pmode0>),
    Pmode1(Surface<'a,Pmode1>),
    Pmode2(Surface<'a,Pmode2>),
    Pmode3(Surface<'a,Pmode3>),
    Pmode4(Surface<'a,Pmode4>),
    Sg4(Surface<'a,Sg4>),
    Sg8(Surface<'a,Sg8>),
    Sg12(Surface<'a,Sg12>),
    Sg24(Surface<'a,Sg24>),
}
macro_rules! visit{($s:expr,$name:ident,$body:expr)=>{match $s{
    AnySurface::Pmode0($name)=>$body,
    AnySurface::Pmode1($name)=>$body,
    AnySurface::Pmode2($name)=>$body,
    AnySurface::Pmode3($name)=>$body,
    AnySurface::Pmode4($name)=>$body,
    AnySurface::Sg4($name)=>$body,
    AnySurface::Sg8($name)=>$body,
    AnySurface::Sg12($name)=>$body,
    AnySurface::Sg24($name)=>$body,
}};}
impl<'a> AnySurface<'a>{

#[doc = "PT: Constrói o valor; consulte as validações e os efeitos de inicialização no contrato do tipo.\n\nEN: Construct the value; see the type contract for validation and initialization effects."]
pub fn new(mode:Mode,memory:&'a mut[u8])->Result<Self>{Ok(match mode{
    Mode::Pmode0=>Self::Pmode0(Surface::new(memory)?),
    Mode::Pmode1=>Self::Pmode1(Surface::new(memory)?),
    Mode::Pmode2=>Self::Pmode2(Surface::new(memory)?),
    Mode::Pmode3=>Self::Pmode3(Surface::new(memory)?),
    Mode::Pmode4=>Self::Pmode4(Surface::new(memory)?),
    Mode::Sg4=>Self::Sg4(Surface::new(memory)?),
    Mode::Sg8=>Self::Sg8(Surface::new(memory)?),
    Mode::Sg12=>Self::Sg12(Surface::new(memory)?),
    Mode::Sg24=>Self::Sg24(Surface::new(memory)?),
    Mode::Vdg=>return Err(Error::InvalidInput),
 })}

#[doc = "PT: Operação `mode`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `mode`; arguments and return follow the signature under the type contract in the library guide."]
pub fn mode(&self)->Mode{match self{
    Self::Pmode0(_)=>Mode::Pmode0,
    Self::Pmode1(_)=>Mode::Pmode1,
    Self::Pmode2(_)=>Mode::Pmode2,
    Self::Pmode3(_)=>Mode::Pmode3,
    Self::Pmode4(_)=>Mode::Pmode4,
    Self::Sg4(_)=>Mode::Sg4,
    Self::Sg8(_)=>Mode::Sg8,
    Self::Sg12(_)=>Mode::Sg12,
    Self::Sg24(_)=>Mode::Sg24,
 }}

#[doc = "PT: Operação `bytes`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `bytes`; arguments and return follow the signature under the type contract in the library guide."]
pub fn bytes(&self)->&[u8]{visit!(self,s,s.bytes())}

#[doc = "PT: Limpa o destino conforme o contrato do tipo; não seleciona outro modo de vídeo.\n\nEN: Clear the destination under its type contract; does not select a different video mode."]
pub fn clear(&mut self,color:DynamicColor)->Result<()>{
  fn run<M:VideoMode>(s:&mut Surface<'_,M>,c:DynamicColor)->Result<()>{s.clear(c.convert::<M>()?);Ok(())}
  visit!(self,s,run(s,color))
 }

#[doc = "PT: Preenche um retângulo lógico semiaberto, recortado antes de acessar a superfície.\n\nEN: Fill a half-open logical rectangle, clipped before accessing the surface."]
pub fn fill_rect(&mut self,rect:Rect,color:DynamicColor,policy:ColorConflictPolicy)->Result<()>{
  fn run<M:VideoMode>(s:&mut Surface<'_,M>,r:Rect,c:DynamicColor,p:ColorConflictPolicy)->Result<()>{s.canvas(p).fill_rect(r,c.convert::<M>()?)}
  visit!(self,s,run(s,rect,color,policy))
 }

#[doc = "PT: Desenha um círculo lógico com diâmetro 2*r+1 e correção de proporção do canvas.\n\nEN: Draw a logical circle with diameter 2*r+1 and the canvas aspect correction."]
pub fn circle(&mut self,center:Point,radius:u16,color:DynamicColor,filled:bool,policy:ColorConflictPolicy)->Result<()>{
  fn run<M:VideoMode>(s:&mut Surface<'_,M>,pt:Point,r:u16,c:DynamicColor,f:bool,p:ColorConflictPolicy)->Result<()>{s.canvas(p).circle(pt,r,c.convert::<M>()?,f)}
  visit!(self,s,run(s,center,radius,color,filled,policy))
 }
}
