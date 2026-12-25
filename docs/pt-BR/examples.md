[Português](../pt-BR/examples.md) · [English](../en/examples.md)

# Programas Rust completos

Cada seção inclui o manifesto e o código real. Os trechos são gerados a partir dos arquivos vinculados, não mantidos como uma segunda implementação. O sucesso é retorno zero; códigos não zero identificam a etapa que falhou. Build e execução têm registros separados.

## runtime-io

Saída textual sem dependência gráfica; imprime RUNTIME IO OK.

Alvos: decb, os9. Sem entrada interativa.

[Cargo.toml](../../examples/runtime-io/Cargo.toml) · [Rust](../../examples/runtime-io/src/lib.rs)

```toml
[package]
name = "coco-runtime-io-demo"
version = "0.1.0"
edition = "2024"

[lib]
crate-type = ["staticlib"]

[features]
default = []
os9-level2 = []

[profile.dev]
panic = "abort"

[profile.release]
opt-level = "z"
lto = "fat"
codegen-units = 1
panic = "abort"

[dependencies]
coco-runtime = { path = "../../crates/coco-runtime", default-features = false }
```

```rust
//! PT: Programa completo; consulte o guia bilíngue.
//! EN: Complete program; see the bilingual guide.
#![no_std]
use coco_runtime::io::{Write,stdout};
fn run()->core::result::Result<(),u16>{stdout().write_all(b"RUNTIME IO OK\n").map_err(|_|1u16)}

#[unsafe(no_mangle)]
pub extern "C" fn coco_main()->u16{match run(){Ok(())=>0,Err(code)=>code}}
#[panic_handler]
fn panic(_: &core::panic::PanicInfo)->!{loop{core::hint::spin_loop();}}
```

```sh
python3 tools/cargo_coco.py --manifest-path examples/runtime-io/Cargo.toml --target decb --release --output build/example-runtime-io-decb
python3 tools/cargo_coco.py --manifest-path examples/runtime-io/Cargo.toml --target os9 --release --features os9-level2 --output build/example-runtime-io-os9
```

## runtime-files

Cria DEMO.TXT, escreve COCO RUST e verifica a releitura binária.

Alvos: decb, os9. Sem entrada interativa.

[Cargo.toml](../../examples/runtime-files/Cargo.toml) · [Rust](../../examples/runtime-files/src/lib.rs)

```toml
[package]
name = "coco-runtime-files-demo"
version = "0.1.0"
edition = "2024"

[lib]
crate-type = ["staticlib"]

[features]
default = []
os9-level2 = []

[profile.dev]
panic = "abort"

[profile.release]
opt-level = "z"
lto = "fat"
codegen-units = 1
panic = "abort"

[dependencies]
coco-runtime = { path = "../../crates/coco-runtime", default-features = false }
```

```rust
//! PT: Programa completo; consulte o guia bilíngue.
//! EN: Complete program; see the bilingual guide.
#![no_std]
use coco_runtime::{fs::File,io::{Read,Write}};
fn run()->core::result::Result<(),u16>{
 let mut file=File::create("DEMO.TXT").map_err(|_|1u16)?;
 file.write_all(b"COCO RUST").map_err(|_|2u16)?;file.close().map_err(|_|3u16)?;
 let mut file=File::open("DEMO.TXT").map_err(|_|4u16)?;let mut bytes=[0;9];
 file.read_exact(&mut bytes).map_err(|_|5u16)?;file.close().map_err(|_|6u16)?;
 if bytes!=*b"COCO RUST"{return Err(7);}Ok(())
}

#[unsafe(no_mangle)]
pub extern "C" fn coco_main()->u16{match run(){Ok(())=>0,Err(code)=>code}}
#[panic_handler]
fn panic(_: &core::panic::PanicInfo)->!{loop{core::hint::spin_loop();}}
```

```sh
python3 tools/cargo_coco.py --manifest-path examples/runtime-files/Cargo.toml --target decb --release --output build/example-runtime-files-decb
python3 tools/cargo_coco.py --manifest-path examples/runtime-files/Cargo.toml --target os9 --release --features os9-level2 --output build/example-runtime-files-os9
```

## runtime-input

Consulta uma tecla sem bloquear; se não houver tecla, espera. Consome o primeiro evento e restaura as opções.

Alvos: decb, os9. Interativo: pressione uma tecla.

[Cargo.toml](../../examples/runtime-input/Cargo.toml) · [Rust](../../examples/runtime-input/src/lib.rs)

```toml
[package]
name = "coco-runtime-input-demo"
version = "0.1.0"
edition = "2024"

[lib]
crate-type = ["staticlib"]

[features]
default = []
os9-level2 = []

[profile.dev]
panic = "abort"

[profile.release]
opt-level = "z"
lto = "fat"
codegen-units = 1
panic = "abort"

[dependencies]
coco-runtime = { path = "../../crates/coco-runtime", default-features = false }
coco-console = { path = "../../crates/coco-console", default-features = false }
```

```rust
//! PT: Programa completo; consulte o guia bilíngue.
//! EN: Complete program; see the bilingual guide.
#![no_std]
use coco_console::{Keyboard,KeyEncoding};
fn run()->core::result::Result<(),u16>{
 #[cfg(target_os="decb")]{
  let mut firmware=unsafe{coco_runtime::basic::Firmware::claim()}.map_err(|_|1u16)?;
  let input=coco_console::platform::FirmwareInput::new(&mut firmware);
  let mut keyboard=Keyboard::with_encoding(input,KeyEncoding::ColorBasic);
  let pending=keyboard.try_read_key().map_err(|_|2u16)?;
  let _key=match pending{Some(key)=>key,None=>keyboard.read_key().map_err(|_|3u16)?};keyboard.close().map_err(|_|4u16)?;
 }
 #[cfg(target_os="os9")]{
  let file=coco_runtime::fs::File::open("/term").map_err(|_|1u16)?;
  let input=unsafe{coco_console::platform::Os9Input::claim(file)}.map_err(|_|2u16)?;
  let mut keyboard=Keyboard::with_encoding(input,KeyEncoding::Os9);
  let pending=keyboard.try_read_key().map_err(|_|3u16)?;
  let _key=match pending{Some(key)=>key,None=>keyboard.read_key().map_err(|_|4u16)?};keyboard.close().map_err(|_|5u16)?;
 }
 Ok(())
}

#[unsafe(no_mangle)]
pub extern "C" fn coco_main()->u16{match run(){Ok(())=>0,Err(code)=>code}}
#[panic_handler]
fn panic(_: &core::panic::PanicInfo)->!{loop{core::hint::spin_loop();}}
```

```sh
python3 tools/cargo_coco.py --manifest-path examples/runtime-input/Cargo.toml --target decb --release --output build/example-runtime-input-decb
python3 tools/cargo_coco.py --manifest-path examples/runtime-input/Cargo.toml --target os9 --release --features os9-level2 --output build/example-runtime-input-os9
```

## graphics-ram

Desenha retângulo, círculo e texto em RAM; não muda o vídeo exibido.

Alvos: decb, os9. Sem entrada interativa.

[Cargo.toml](../../examples/graphics-ram/Cargo.toml) · [Rust](../../examples/graphics-ram/src/lib.rs)

```toml
[package]
name = "coco-graphics-ram-demo"
version = "0.1.0"
edition = "2024"

[lib]
crate-type = ["staticlib"]

[features]
default = []
os9-level2 = []

[profile.dev]
panic = "abort"

[profile.release]
opt-level = "z"
lto = "fat"
codegen-units = 1
panic = "abort"

[dependencies]
coco-graphics = { path = "../../crates/coco-graphics", default-features = false }
```

```rust
//! PT: Programa completo; consulte o guia bilíngue.
//! EN: Complete program; see the bilingual guide.
#![no_std]
use coco_graphics::{*,font::Font};
static mut PIXELS:[u8;6144]=[0;6144];
fn run()->core::result::Result<(),u16>{
 let bytes=unsafe{&mut *core::ptr::addr_of_mut!(PIXELS)};
 let mut surface=Surface::<Pmode4>::new(bytes).map_err(|_|1u16)?;
 let font=Font::new(&[0x60,0x90,0x90,0xf0,0x90,0x90,0,0],b'A',4,8).map_err(|_|2u16)?;
 let mut canvas=surface.canvas(ColorConflictPolicy::RejectConflict);
 canvas.rect(Rect::new(8,8,64,64),BinaryColor::On).map_err(|_|3u16)?;
 canvas.circle(Point::new(128,96),24,BinaryColor::On,true).map_err(|_|4u16)?;
 canvas.text(Point::new(16,16),"A",&font,BinaryColor::On,None,None).map_err(|_|5u16)?;
 if surface.pixel(128,96).map_err(|_|6u16)?!=BinaryColor::On{return Err(7);}Ok(())
}

#[unsafe(no_mangle)]
pub extern "C" fn coco_main()->u16{match run(){Ok(())=>0,Err(code)=>code}}
#[panic_handler]
fn panic(_: &core::panic::PanicInfo)->!{loop{core::hint::spin_loop();}}
```

```sh
python3 tools/cargo_coco.py --manifest-path examples/graphics-ram/Cargo.toml --target decb --release --output build/example-graphics-ram-decb
python3 tools/cargo_coco.py --manifest-path examples/graphics-ram/Cargo.toml --target os9 --release --features os9-level2 --output build/example-graphics-ram-os9
```

## graphics-sg24

Demonstra escrita de par, rejeição de conflito, preservação e recoloração do vizinho, em RAM.

Alvos: decb, os9. Sem entrada interativa.

[Cargo.toml](../../examples/graphics-sg24/Cargo.toml) · [Rust](../../examples/graphics-sg24/src/lib.rs)

```toml
[package]
name = "coco-graphics-sg24-demo"
version = "0.1.0"
edition = "2024"

[lib]
crate-type = ["staticlib"]

[features]
default = []
os9-level2 = []

[profile.dev]
panic = "abort"

[profile.release]
opt-level = "z"
lto = "fat"
codegen-units = 1
panic = "abort"

[dependencies]
coco-graphics = { path = "../../crates/coco-graphics", default-features = false }
```

```rust
//! PT: Programa completo; consulte o guia bilíngue.
//! EN: Complete program; see the bilingual guide.
#![no_std]
use coco_graphics::*;
static mut PIXELS:[u8;6144]=[0;6144];
fn run()->core::result::Result<(),u16>{
 let mut surface=Surface::<Sg24>::new(unsafe{&mut *core::ptr::addr_of_mut!(PIXELS)}).map_err(|_|1u16)?;
 surface.write_pair(5,20,Ink::Red,true,true).map_err(|_|2u16)?;
 if surface.try_set_pixel(10,20,SgColor::Ink(Ink::Blue))!=Err(Error::ColorConflict){return Err(3);}
 surface.write_pixel(10,20,SgColor::Ink(Ink::Blue),ColorConflictPolicy::PreserveGroupColor).map_err(|_|4u16)?;
 if surface.pixel(10,20).map_err(|_|5u16)?!=SgColor::Ink(Ink::Red){return Err(6);}
 surface.set_pixel_recoloring_pair(10,20,SgColor::Ink(Ink::Blue)).map_err(|_|7u16)?;
 if surface.pixel(11,20).map_err(|_|8u16)?!=SgColor::Ink(Ink::Blue){return Err(9);}Ok(())
}

#[unsafe(no_mangle)]
pub extern "C" fn coco_main()->u16{match run(){Ok(())=>0,Err(code)=>code}}
#[panic_handler]
fn panic(_: &core::panic::PanicInfo)->!{loop{core::hint::spin_loop();}}
```

```sh
python3 tools/cargo_coco.py --manifest-path examples/graphics-sg24/Cargo.toml --target decb --release --output build/example-graphics-sg24-decb
python3 tools/cargo_coco.py --manifest-path examples/graphics-sg24/Cargo.toml --target os9 --release --features os9-level2 --output build/example-graphics-sg24-os9
```

## graphics-aspect

Desenha em PMODE 3 com coordenadas lógicas quadradas e verifica a região resultante.

Alvos: decb, os9. Sem entrada interativa.

[Cargo.toml](../../examples/graphics-aspect/Cargo.toml) · [Rust](../../examples/graphics-aspect/src/lib.rs)

```toml
[package]
name = "coco-graphics-aspect-demo"
version = "0.1.0"
edition = "2024"

[lib]
crate-type = ["staticlib"]

[features]
default = []
os9-level2 = []

[profile.dev]
panic = "abort"

[profile.release]
opt-level = "z"
lto = "fat"
codegen-units = 1
panic = "abort"

[dependencies]
coco-graphics = { path = "../../crates/coco-graphics", default-features = false }
```

```rust
//! PT: Programa completo; consulte o guia bilíngue.
//! EN: Complete program; see the bilingual guide.
#![no_std]
use coco_graphics::*;
static mut PIXELS:[u8;6144]=[0;6144];
fn run()->core::result::Result<(),u16>{
 let mut surface=Surface::<Pmode3>::new(unsafe{&mut *core::ptr::addr_of_mut!(PIXELS)}).map_err(|_|1u16)?;
 let ink=Index2::new(2).unwrap();let mut canvas=surface.canvas(ColorConflictPolicy::RejectConflict);
 canvas.fill_rect(Rect::new(16,16,32,32),ink).map_err(|_|2u16)?;
 canvas.circle(Point::new(128,96),32,ink,false).map_err(|_|3u16)?;
 // PT: 32 unidades lógicas = 16 pixels horizontais e 32 verticais.
 // EN: 32 logical units = 16 horizontal pixels and 32 vertical pixels.
 if surface.pixel(8,16).map_err(|_|4u16)?!=ink||surface.pixel(23,47).map_err(|_|5u16)?!=ink{return Err(6);}Ok(())
}

#[unsafe(no_mangle)]
pub extern "C" fn coco_main()->u16{match run(){Ok(())=>0,Err(code)=>code}}
#[panic_handler]
fn panic(_: &core::panic::PanicInfo)->!{loop{core::hint::spin_loop();}}
```

```sh
python3 tools/cargo_coco.py --manifest-path examples/graphics-aspect/Cargo.toml --target decb --release --output build/example-graphics-aspect-decb
python3 tools/cargo_coco.py --manifest-path examples/graphics-aspect/Cargo.toml --target os9 --release --features os9-level2 --output build/example-graphics-aspect-os9
```

## video-hdb

Apresenta um círculo em PMODE 4 por um intervalo curto e restaura o modo anterior. Exige RAM reservada.

Alvos: decb. Sem entrada interativa.

[Cargo.toml](../../examples/video-hdb/Cargo.toml) · [Rust](../../examples/video-hdb/src/lib.rs)

```toml
[package]
name = "coco-video-hdb-demo"
version = "0.1.0"
edition = "2024"

[lib]
crate-type = ["staticlib"]

[features]
default = []
os9-level2 = []

[profile.dev]
panic = "abort"

[profile.release]
opt-level = "z"
lto = "fat"
codegen-units = 1
panic = "abort"

[dependencies]
coco-runtime = { path = "../../crates/coco-runtime", default-features = false }
coco-graphics = { path = "../../crates/coco-graphics", default-features = false }
coco-video = { path = "../../crates/coco-video" }
```

```rust
//! PT: Programa completo; consulte o guia bilíngue.
//! EN: Complete program; see the bilingual guide.
#![no_std]
#[cfg(not(target_os="decb"))]
compile_error!("This example requires the decb target");
use coco_graphics::*;
use coco_video::{VideoMemory,DisplayConfig};
fn run()->core::result::Result<(),u16>{
 #[cfg(target_os="decb")]{
  use coco_video::hdb::{HdbDisplay,VideoState,Machine};
  // PT: O launcher --console-buffer reserva a RAM. EN: --console-buffer reserves RAM.
  unsafe extern "C"{static mut __coco_console_framebuffer:u8;}
  let bytes=unsafe{core::slice::from_raw_parts_mut(core::ptr::addr_of_mut!(__coco_console_framebuffer),6144)};
  let mut surface=Surface::<Pmode4>::new(bytes).map_err(|_|1u16)?;
  surface.canvas(ColorConflictPolicy::RejectConflict).circle(Point::new(128,96),48,BinaryColor::On,false).map_err(|_|2u16)?;
  let mut display=unsafe{HdbDisplay::present(surface,VideoState::BASIC,Machine::Coco12,DisplayConfig::default())}.map_err(|_|3u16)?;
  for _ in 0..25000u16{unsafe{let _=core::ptr::read_volatile(0x112 as*const u8);}}
  display.close().map_err(|_|4u16)?;
 }
 Ok(())
}

#[unsafe(no_mangle)]
pub extern "C" fn coco_main()->u16{match run(){Ok(())=>0,Err(code)=>code}}
#[panic_handler]
fn panic(_: &core::panic::PanicInfo)->!{loop{core::hint::spin_loop();}}
```

```sh
python3 tools/cargo_coco.py --manifest-path examples/video-hdb/Cargo.toml --target decb --release --console-buffer --output build/example-video-hdb-decb
```

## video-os9

Abre um dispositivo VDG dedicado, desenha com memória mapeada, espera e libera os recursos.

Alvos: os9. Sem entrada interativa.

[Cargo.toml](../../examples/video-os9/Cargo.toml) · [Rust](../../examples/video-os9/src/lib.rs)

```toml
[package]
name = "coco-video-os9-demo"
version = "0.1.0"
edition = "2024"

[lib]
crate-type = ["staticlib"]

[features]
default = []
os9-level2 = []

[profile.dev]
panic = "abort"

[profile.release]
opt-level = "z"
lto = "fat"
codegen-units = 1
panic = "abort"

[dependencies]
coco-runtime = { path = "../../crates/coco-runtime", default-features = false }
coco-graphics = { path = "../../crates/coco-graphics", default-features = false }
coco-video = { path = "../../crates/coco-video" }
```

```rust
//! PT: Programa completo; consulte o guia bilíngue.
//! EN: Complete program; see the bilingual guide.
#![no_std]
#[cfg(not(target_os="os9"))]
compile_error!("This example requires the os9 target");
fn run()->core::result::Result<(),u16>{
 #[cfg(target_os="os9")]{
  use coco_graphics::*;use coco_video::{VideoMemory,DisplayConfig,os9::{Os9Display,Os9Level}};
  use coco_runtime::fs::OpenOptions;
  let level=if cfg!(feature="os9-level2"){Os9Level::Two}else{Os9Level::One};
  let device=if cfg!(feature="os9-level2"){"/v1"}else{"/term"};
  let file=OpenOptions::new().read(true).write(true).open(device).map_err(|_|1u16)?;
  let mut display=unsafe{Os9Display::open(file,Mode::Pmode4,level,DisplayConfig::default())}.map_err(|_|2u16)?;
  {let mut surface=coco_video::clear_surface::<Pmode4>(&mut display).map_err(|_|3u16)?;
   surface.canvas(ColorConflictPolicy::RejectConflict).rect(Rect::new(32,32,128,96),BinaryColor::On).map_err(|_|4u16)?;}
  coco_runtime::time::sleep_ticks(30).map_err(|_|5u16)?;display.close().map_err(|_|6u16)?;
 }
 Ok(())
}

#[unsafe(no_mangle)]
pub extern "C" fn coco_main()->u16{match run(){Ok(())=>0,Err(code)=>code}}
#[panic_handler]
fn panic(_: &core::panic::PanicInfo)->!{loop{core::hint::spin_loop();}}
```

```sh
python3 tools/cargo_coco.py --manifest-path examples/video-os9/Cargo.toml --target os9 --release --features os9-level2 --output build/example-video-os9-os9
```

## console-native

Escreve texto e ANSI no VDG nativo, sem dependências gráficas.

Alvos: decb, os9. Sem entrada interativa.

[Cargo.toml](../../examples/console-native/Cargo.toml) · [Rust](../../examples/console-native/src/lib.rs)

```toml
[package]
name = "coco-console-native-demo"
version = "0.1.0"
edition = "2024"

[lib]
crate-type = ["staticlib"]

[features]
default = []
os9-level2 = []

[profile.dev]
panic = "abort"

[profile.release]
opt-level = "z"
lto = "fat"
codegen-units = 1
panic = "abort"

[dependencies]
coco-runtime = { path = "../../crates/coco-runtime", default-features = false }
coco-console = { path = "../../crates/coco-console", default-features = false }
```

```rust
//! PT: Programa completo; consulte o guia bilíngue.
//! EN: Complete program; see the bilingual guide.
#![no_std]
use coco_console::{Terminal,CellRenderer,native::NativeVdgRenderer};
fn greet(renderer:impl CellRenderer)->core::result::Result<(),u16>{
 let mut terminal=Terminal::new(renderer).map_err(|_|1u16)?;
 terminal.write_str("CONSOLE NATIVE OK\x1b[2;1HANSI").map_err(|_|2u16)?;
 terminal.set_line_wrap(false).map_err(|_|3u16)?;terminal.set_auto_scroll(false).map_err(|_|4u16)?;
 terminal.close().map_err(|_|5u16)
}
fn run()->core::result::Result<(),u16>{
 #[cfg(target_os="decb")]{return greet(NativeVdgRenderer::new(unsafe{core::slice::from_raw_parts_mut(0x400 as*mut u8,512)}).map_err(|_|1u16)?);}
 #[cfg(target_os="os9")]{
  use coco_console::platform::{Os9TextScreen,Os9Level};
  let level=if cfg!(feature="os9-level2"){Os9Level::Two}else{Os9Level::One};
  let path=if cfg!(feature="os9-level2"){"/v1"}else{"/term"};
  let file=coco_runtime::fs::OpenOptions::new().read(true).write(true).open(path).map_err(|_|1u16)?;
  return greet(NativeVdgRenderer::new(unsafe{Os9TextScreen::claim(file,level)}.map_err(|_|2u16)?).map_err(|_|3u16)?);
 }
 #[allow(unreachable_code)]Ok(())
}

#[unsafe(no_mangle)]
pub extern "C" fn coco_main()->u16{match run(){Ok(())=>0,Err(code)=>code}}
#[panic_handler]
fn panic(_: &core::panic::PanicInfo)->!{loop{core::hint::spin_loop();}}
```

```sh
python3 tools/cargo_coco.py --manifest-path examples/console-native/Cargo.toml --target decb --release --output build/example-console-native-decb
python3 tools/cargo_coco.py --manifest-path examples/console-native/Cargo.toml --target os9 --release --features os9-level2 --output build/example-console-native-os9
```

## console-fonts

Usa 51 colunas, altera o glifo A em RAM e desenha novamente. Exige RAM de vídeo reservada.

Alvos: decb. Sem entrada interativa.

[Cargo.toml](../../examples/console-fonts/Cargo.toml) · [Rust](../../examples/console-fonts/src/lib.rs)

```toml
[package]
name = "coco-console-fonts-demo"
version = "0.1.0"
edition = "2024"

[lib]
crate-type = ["staticlib"]

[features]
default = []
os9-level2 = []

[profile.dev]
panic = "abort"

[profile.release]
opt-level = "z"
lto = "fat"
codegen-units = 1
panic = "abort"

[dependencies]
coco-runtime = { path = "../../crates/coco-runtime", default-features = false }
coco-graphics = { path = "../../crates/coco-graphics", default-features = false }
coco-video = { path = "../../crates/coco-video" }
coco-console = { path = "../../crates/coco-console", features = ["bitmap"] }
```

```rust
//! PT: Programa completo; consulte o guia bilíngue.
//! EN: Complete program; see the bilingual guide.
#![no_std]
#[cfg(not(target_os="decb"))]
compile_error!("This example requires the decb target");
fn run()->core::result::Result<(),u16>{
 #[cfg(target_os="decb")]{
  use coco_console::{CellRenderer,Cell,Position,Style,display::BitmapRenderer};
  use coco_graphics::{*,font::Font};use coco_video::{DisplayConfig,hdb::{HdbDisplay,VideoState,Machine}};
  unsafe extern "C"{static mut __coco_console_framebuffer:u8;}
  let bytes=unsafe{core::slice::from_raw_parts_mut(core::ptr::addr_of_mut!(__coco_console_framebuffer),6144)};
  let display=unsafe{HdbDisplay::claim(Mode::Pmode4,bytes,VideoState::BASIC,Machine::Coco12,DisplayConfig::default())}.map_err(|_|1u16)?;
  let mut glyph=[0x70,0x88,0x88,0xf8,0x88,0x88,0,0];
  let font=Font::from_mut(&mut glyph,b'A',5,8).map_err(|_|2u16)?;
  let mut renderer=BitmapRenderer::<Pmode4,_>::from_video(display,font,51,ColorConflictPolicy::RejectConflict).map_err(|_|3u16)?;
  renderer.draw_cell(Position::new(3,3),Cell::new(b'A',Style::DEFAULT)).map_err(|_|4u16)?;
  renderer.font_mut().unwrap().set_glyph(b'A',&[0xf8,0x88,0x88,0xf8,0x88,0x88,0,0]).map_err(|_|5u16)?;
  renderer.draw_cell(Position::new(10,3),Cell::new(b'A',Style::DEFAULT)).map_err(|_|6u16)?;
  for _ in 0..25000u16{unsafe{let _=core::ptr::read_volatile(0x112 as*const u8);}}
  renderer.close().map_err(|_|7u16)?;
 }
 Ok(())
}

#[unsafe(no_mangle)]
pub extern "C" fn coco_main()->u16{match run(){Ok(())=>0,Err(code)=>code}}
#[panic_handler]
fn panic(_: &core::panic::PanicInfo)->!{loop{core::hint::spin_loop();}}
```

```sh
python3 tools/cargo_coco.py --manifest-path examples/console-fonts/Cargo.toml --target decb --release --console-buffer --output build/example-console-fonts-decb
```

## graphics-embedded

Habilita somente a integração opcional DrawTarget e desenha num canvas SG24 com política explícita.

Alvos: decb, os9. Sem entrada interativa.

[Cargo.toml](../../examples/graphics-embedded/Cargo.toml) · [Rust](../../examples/graphics-embedded/src/lib.rs)

```toml
[package]
name = "coco-graphics-embedded-demo"
version = "0.1.0"
edition = "2024"

[lib]
crate-type = ["staticlib"]

[features]
default = []
os9-level2 = []

[profile.dev]
panic = "abort"

[profile.release]
opt-level = "z"
lto = "fat"
codegen-units = 1
panic = "abort"

[dependencies]
coco-graphics = { path = "../../crates/coco-graphics", features = ["embedded-graphics"] }
embedded-graphics-core = { path = "../../crates/coco-graphics/vendor/embedded-graphics-core" }
```

```rust
//! PT: Programa completo; consulte o guia bilíngue.
//! EN: Complete program; see the bilingual guide.
#![no_std]
use coco_graphics::*;
use embedded_graphics_core::{draw_target::DrawTarget,geometry::{Point as EgPoint,Size},primitives::Rectangle,Pixel};
static mut PIXELS:[u8;6144]=[0;6144];
fn run()->core::result::Result<(),u16>{
 let mut surface=Surface::<Sg24>::new(unsafe{&mut *core::ptr::addr_of_mut!(PIXELS)}).map_err(|_|1u16)?;
 let mut canvas=surface.canvas(ColorConflictPolicy::RecolorGroup);
 canvas.fill_solid(&Rectangle::new(EgPoint::new(16,16),Size::new(64,64)),SgColor::Ink(Ink::Red)).map_err(|_|2u16)?;
 canvas.draw_iter([Pixel(EgPoint::new(128,96),SgColor::Ink(Ink::Blue))]).map_err(|_|3u16)?;
 if surface.pixel(4,16).map_err(|_|4u16)?!=SgColor::Ink(Ink::Red){return Err(5);}Ok(())
}

#[unsafe(no_mangle)]
pub extern "C" fn coco_main()->u16{match run(){Ok(())=>0,Err(code)=>code}}
#[panic_handler]
fn panic(_: &core::panic::PanicInfo)->!{loop{core::hint::spin_loop();}}
```

```sh
python3 tools/cargo_coco.py --manifest-path examples/graphics-embedded/Cargo.toml --target decb --release --output build/example-graphics-embedded-decb
python3 tools/cargo_coco.py --manifest-path examples/graphics-embedded/Cargo.toml --target os9 --release --features os9-level2 --output build/example-graphics-embedded-os9
```

## all-ram

Executa código e dados na RAM alta, verifica um arquivo de troca de 40 KiB com cache de 8 KiB, restaura um buffer inteiro e retorna ao BASIC. Use cache6 para cache de 6 KiB.

Alvos: decb. Sem entrada interativa.

[Cargo.toml](../../examples/all-ram/Cargo.toml) · [Rust](../../examples/all-ram/src/lib.rs)

```toml
[package]
name = "coco-all-ram-demo"
version = "0.1.0"
edition = "2024"

[lib]
crate-type = ["staticlib"]

[features]
default = []
cache6 = []
large-swap = []

[profile.dev]
panic = "abort"

[profile.release]
opt-level = "z"
lto = "fat"
codegen-units = 1
panic = "abort"

[dependencies]
coco-runtime = { path = "../../crates/coco-runtime", default-features = false, features = ["swap"] }
```

```rust
//! PT: HDB-DOS com ROM desmapeada e troca explícita em arquivo.
//! EN: HDB-DOS with ROM unmapped and explicit disk-backed storage.
#![no_std]
#[cfg(not(all(target_os="decb",coco_all_ram)))]
compile_error!("Build with cargo_coco.py --target decb --all-ram");
use coco_runtime::{io::{Write,stdout,Error},swap::{SwapFile,PageCache,CacheSlot}};
const VIRTUAL_PAGES:u32=if cfg!(feature="large-swap"){352}else{128};
const CHECKPOINT:u32=VIRTUAL_PAGES*256;
const STORE_BYTES:u32=CHECKPOINT+8192;
static IMAGE:[u8;16384]=pattern();
const CACHE_BYTES:usize=if cfg!(feature="cache6"){6144}else{8192};
static mut CACHE:[u8;CACHE_BYTES]=[0;CACHE_BYTES];
static mut SLOTS:[CacheSlot;CACHE_BYTES/256]=[CacheSlot::EMPTY;CACHE_BYTES/256];
static mut DONE:u16=0;
const fn pattern()->[u8;16384]{let mut b=[0;16384];let mut i=0;while i<b.len(){b[i]=(i as u8).wrapping_mul(37)^((i>>8)as u8);i+=1;}b}
fn value(page:u32,byte:usize)->u8{(page as u8).wrapping_mul(13)^((page>>8)as u8).wrapping_mul(91)^(byte as u8).wrapping_mul(7)}
// Place this function after constants to exercise execution above the ROM edge.
#[unsafe(link_section=".coco_high_text")]
#[inline(never)]
fn run()->Result<(),u16>{
 if (run as*const()as usize)<0x8000{return Err(1);}
 for i in 0..IMAGE.len(){if unsafe{core::ptr::read_volatile(IMAGE.as_ptr().add(i))}!=(i as u8).wrapping_mul(37)^((i>>8)as u8){return Err(2);}}
 let buffer=unsafe{&mut *core::ptr::addr_of_mut!(CACHE)};
 if (buffer.as_ptr()as usize)<0x8000{return Err(3);}
 let mut swap=SwapFile::create_new("RUST.SWP",STORE_BYTES).map_err(|_|4u16)?;
 {
  let slots=unsafe{&mut *core::ptr::addr_of_mut!(SLOTS)};
  let mut cache=PageCache::<_,256>::new(&mut swap,buffer,slots).map_err(|_|5u16)?;
  for page in 0..VIRTUAL_PAGES{let bytes=cache.page_mut(page).map_err(|_|6u16)?;for i in 0..256{bytes[i]=value(page,i);}}
  cache.flush().map_err(|_|7u16)?;
  for page in (0..VIRTUAL_PAGES).rev(){let bytes=cache.page(page).map_err(|_|8u16)?;for i in 0..256{if bytes[i]!=value(page,i){return Err(9);}}}
  cache.flush().map_err(|_|10u16)?;
 }
 // PT: Reutiliza o buffer RAM depois de salvar. EN: Reuse RAM after saving it.
 buffer.fill(0x5a);swap.save(CHECKPOINT,buffer).map_err(|_|11u16)?;
 buffer.fill(0);swap.restore(CHECKPOINT,buffer).map_err(|_|12u16)?;
 if buffer.iter().any(|&b|b!=0x5a){return Err(13);}
 if swap.save(u32::MAX,&[1])!=Err(Error::InvalidInput){return Err(20);}
 swap.close().map_err(|_|14u16)?;
 let mut reopened=SwapFile::open("RUST.SWP").map_err(|_|21u16)?;
 if reopened.len()!=STORE_BYTES{return Err(22);}
 reopened.restore(0,&mut buffer[..256]).map_err(|_|23u16)?;
 for i in 0..256{if buffer[i]!=value(0,i){return Err(24);}}
 reopened.close().map_err(|_|25u16)?;
 // PT: ROM só é mapeada dentro dos gates. EN: ROM is mapped only inside gates.
 let mut firmware=unsafe{coco_runtime::basic::Firmware::claim()}.map_err(|_|15u16)?;
 let four={let mut math=firmware.float_math().map_err(|_|16u16)?;
  let number=math.from_i16(1234);if math.to_i16(number).map_err(|_|17u16)?!=1234{return Err(18);}
  let other=math.from_i16(3);let sum=math.add(&number,&other).map_err(|_|27u16)?;
  if math.to_i16(sum).map_err(|_|28u16)?!=1237{return Err(29);}math.from_i16(4)};
 let root={let mut math=firmware.extended_float_math().map_err(|_|30u16)?;math.sqrt(&four).map_err(|_|31u16)?};
 if firmware.float_math().map_err(|_|32u16)?.to_i16(root).map_err(|_|33u16)?!=2{return Err(34);}
 unsafe extern "C" fn ignored_irq(){}
 if !matches!(unsafe{firmware.vsync(ignored_irq)},Err(coco_runtime::basic::Error::UnsupportedSource)){return Err(26);}
 let _=firmware.poll_key();let _=firmware.joysticks();
 firmware.write(b"ALL-RAM SWAP OK\n");
 stdout().write_all(b"RETURNING TO BASIC\n").map_err(|_|19u16)?;
 unsafe{core::ptr::write_volatile(core::ptr::addr_of_mut!(DONE),0x64a5);}
 Ok(())
}
#[unsafe(no_mangle)]
pub extern "C" fn coco_main()->u16{match run(){Ok(())=>0,Err(code)=>code}}
#[panic_handler]
fn panic(_: &core::panic::PanicInfo)->!{loop{core::hint::spin_loop();}}
```

```sh
python3 tools/cargo_coco.py --manifest-path examples/all-ram/Cargo.toml --target decb --release --all-ram --output build/example-all-ram-decb
```

## Viewer com panning

[Programa](../../examples/console-demo/src/lib.rs) e [manifesto](../../examples/console-demo/Cargo.toml). Use as quatro setas ou H/J/K/L para mover a janela, W para quebra de palavras, C para cores, S para fonte e Q para sair. A janela centralizada usa moldura fixa, texto retido sem cópia, cache e kernel de glifos 6809. Oferece VDG, PMODE 2/3/4 e SG8/12/24. Fontes 3×5 são maiúsculas; somente 5×7 permite minúsculas e negrito. Sublinhado contínuo e tracejado são distintos. Veja [o guia do demo](../../examples/console-demo/README.md).

```sh
python3 tools/cargo_coco.py --manifest-path examples/console-demo/Cargo.toml --target decb --release --console-buffer --output build/viewer-native32
python3 tools/cargo_coco.py --manifest-path examples/console-demo/Cargo.toml --target decb --release --console-buffer --features pmode4 --output build/viewer32
python3 tools/cargo_coco.py --manifest-path examples/console-demo/Cargo.toml --target decb --release --console-buffer --features columns40 --output build/viewer40
python3 tools/cargo_coco.py --manifest-path examples/console-demo/Cargo.toml --target decb --release --console-buffer --features columns42 --output build/viewer42
python3 tools/cargo_coco.py --manifest-path examples/console-demo/Cargo.toml --target decb --release --console-buffer --features columns51 --output build/viewer51
```
