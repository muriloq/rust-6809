#![no_std]
use coco_console::{Cell, CellRenderer as Display, Input, Keyboard, Key, KeyEncoding, Result, Terminal};
#[cfg(any(all(feature="columns40",feature="columns42"),all(feature="columns40",feature="columns51"),all(feature="columns42",feature="columns51")))]
compile_error!("select only one of columns40, columns42 or columns51");

fn viewer<B: Display, I: Input>(display:B,input:I,encoding:KeyEncoding,cells:&mut [Cell])->Result<()> {
    // A 64-column logical canvas; 16 rows in native mode, 24 in PMODE 4.
    let mut terminal=Terminal::with_canvas(display,64,cells)?;
    terminal.set_auto_scroll(false)?;
    terminal.set_line_wrap(false)?;
    terminal.batch().at(0,0).text("LEFT/RIGHT: pan    Q: quit").at(0,2)
        .text("This line continues beyond the visible screen. Pan to read it.")
        .at(2,4).text("+---+").down(1).left(5).text("|   |")
        .down(1).left(5).text("+---+").finish()?;
    #[cfg(feature="pmode4")]
    terminal.batch().at(0,9).text("Minúsculas: ação, café, português.")
        .at(0,11).text("\x1b[1mNegrito: ÁÉÍÓÚ ãõç\x1b[22m")
        .at(0,13).text("\x1b[4mSublinhado: àâêô ü\x1b[24m")
        .at(0,15).text("\x1b[1;4mAmbos: ABC abc Çç\x1b[0m").finish()?;
    terminal.set_cursor_visible(false)?;
    let mut keyboard=Keyboard::with_encoding(input,encoding);
    loop {
        match keyboard.read_key()? {
            Key::Left|Key::Char(b'h'|b'H')=>terminal.pan_left(4)?,
            Key::Right|Key::Char(b'l'|b'L')=>terminal.pan_right(4)?,
            Key::Char(b'q')|Key::Char(b'Q')|Key::Escape=>break,
            _=>(),
        }
    }
    keyboard.close()?;
    terminal.close()
}
#[cfg(feature="pmode4")]
fn font()->coco_console::font::Font<'static> {
    use coco_console::font::*;
    #[cfg(feature="columns51")] let(data,width)=(&FONT_5X8,5);
    #[cfg(all(any(feature="columns40",feature="columns42"),not(feature="columns51")))] let(data,width)=(&FONT_6X8,6);
    #[cfg(not(any(feature="columns40",feature="columns42",feature="columns51")))] let(data,width)=(&FONT_8X8,8);
    match Font::new(data,32,width,8){Ok(f)=>f,Err(_)=>loop{}}
}
#[cfg(feature="pmode4")]
fn columns()->u16 {
    #[cfg(feature="columns51")] {51}
    #[cfg(all(feature="columns42",not(feature="columns51")))] {42}
    #[cfg(all(feature="columns40",not(any(feature="columns42",feature="columns51"))))] {40}
    #[cfg(not(any(feature="columns40",feature="columns42",feature="columns51")))] {32}
}
#[unsafe(no_mangle)]
pub extern "C" fn coco_main()->u16 {
    #[cfg(target_os="decb")]
    let result=(||->Result<()> {
        use coco_console::platform::FirmwareInput;
        #[cfg(feature="pmode4")]
        let display=unsafe{
            use coco_video::{Mode,DisplayConfig,hdb::{HdbDisplay,VideoState,Machine}};
            unsafe extern "C" {static mut __coco_console_framebuffer:u8;}
            let memory=core::slice::from_raw_parts_mut(core::ptr::addr_of_mut!(__coco_console_framebuffer),6144);
            let video=HdbDisplay::claim(Mode::Pmode4,memory,VideoState::BASIC,Machine::Coco12,DisplayConfig::default())?;
            coco_console::display::BitmapRenderer::<coco_graphics::Pmode4,_>::from_video(video,font(),columns(),coco_graphics::ColorConflictPolicy::RecolorGroup)?
        };
        #[cfg(not(feature="pmode4"))]
        let display=coco_console::native::NativeVdgRenderer::new(unsafe{core::slice::from_raw_parts_mut(0x400 as*mut u8,512)})?;
        let mut firmware=unsafe{coco_runtime::basic::Firmware::claim()}.map_err(|_|coco_console::Error::Unsupported)?;
        unsafe extern "C" { static mut __coco_console_canvas:u8; }
        let cells=unsafe{core::slice::from_raw_parts_mut(core::ptr::addr_of_mut!(__coco_console_canvas).cast::<Cell>(),64*24)};
        viewer(display,FirmwareInput::new(&mut firmware),KeyEncoding::ColorBasic,cells)
    })();
    #[cfg(target_os="os9")]
    let result=(||->Result<()> {
        use coco_runtime::fs::OpenOptions;
        use coco_console::platform::{Os9Input,Os9TextScreen,Os9Level};
        let level=if cfg!(feature="os9-level2"){Os9Level::Two}else{Os9Level::One};
        let default_device=if cfg!(feature="os9-level2"){"/v1"}else{"/term"};
        let device=option_env!("COCO_CONSOLE_DEVICE").unwrap_or(default_device);
        let output=OpenOptions::new().read(true).write(true).open(device)?;
        #[cfg(feature="pmode4")]
        let display={
            let video=unsafe{coco_video::os9::Os9Display::open(output,coco_video::Mode::Pmode4,level,coco_video::DisplayConfig::default())}?;
            coco_console::display::BitmapRenderer::<coco_graphics::Pmode4,_>::from_video(video,font(),columns(),coco_graphics::ColorConflictPolicy::RecolorGroup)?
        };
        #[cfg(not(feature="pmode4"))]
        let display=coco_console::native::NativeVdgRenderer::new(unsafe{Os9TextScreen::claim(output,level)}?)?;
        // Terminal initializes the grid; keep its storage in BSS rather than
        // carrying a second initialized 4608-byte copy in the OS-9 module.
        static mut CELLS:[Cell;64*24]=[Cell::new(0,coco_console::Style::new(0,0));64*24];
        let cells=unsafe{&mut *core::ptr::addr_of_mut!(CELLS)};
        // Allocate/map graphics before a second SCF path allocates its buffer.
        // Level 2 needs a whole free system DAT slot for the 8 KiB gfx block.
        let input=OpenOptions::new().read(true).write(true).open(device)?;
        viewer(display,unsafe{Os9Input::claim(input)}?,KeyEncoding::Os9,cells)
    })();
    #[cfg(not(any(target_os="decb",target_os="os9")))]
    let result:Result<()>=Err(coco_console::Error::Unsupported);
    if result.is_ok(){0}else{1}
}
#[panic_handler]
fn panic(_: &core::panic::PanicInfo)->!{loop{}}
