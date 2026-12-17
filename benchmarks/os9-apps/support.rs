//! Shared I/O for the 6809 OS-9 C ABI. Bytes are raw unless explicitly written as text.
use alloc::vec::Vec;
use core::alloc::{GlobalAlloc, Layout};
use core::ffi::{CStr, c_char};
use core::panic::PanicInfo;
use core::ptr::{self, NonNull};

pub type Result<T = ()> = core::result::Result<T, &'static [u8]>;

type Stream = core::ffi::c_void;

unsafe extern "C" {
    fn malloc(length: usize) -> *mut u8;
    fn free(pointer: *mut u8);
    fn fopen(path: *const c_char, mode: *const c_char) -> *mut Stream;
    fn fdopen(fd: i16, mode: *const c_char) -> *mut Stream;
    fn fclose(stream: *mut Stream) -> i16;
    fn fflush(stream: *mut Stream) -> i16;
    fn setvbuf(stream: *mut Stream, buffer: *mut u8, mode: i16, length: usize) -> i16;
    fn isatty(fd: i16) -> i16;
    fn fgetc(stream: *mut Stream) -> i16;
    fn ferror(stream: *mut Stream) -> i16;
    fn fread(buffer: *mut u8, size: usize, count: usize, stream: *mut Stream) -> usize;
    fn fwrite(buffer: *const u8, size: usize, count: usize, stream: *mut Stream) -> usize;
    fn write(fd: i16, buffer: *const u8, length: usize) -> isize;
    fn _exit(status: i16) -> !;
    #[cfg(not(os9_fixture_clock))]
    fn _os_getime(buffer: *mut u8) -> i16;
}

struct Allocator;

// Keep the pointer returned by malloc immediately before the aligned block.
// Read and write it unaligned so small layouts may request byte alignment.
unsafe impl GlobalAlloc for Allocator {
    unsafe fn alloc(&self, layout: Layout) -> *mut u8 {
        let header = size_of::<*mut u8>();
        let Some(length) = layout.size().checked_add(header + layout.align() - 1) else {
            return ptr::null_mut();
        };
        unsafe {
            let allocation = malloc(length);
            if allocation.is_null() {
                return allocation;
            }
            let start = allocation.add(header);
            let aligned = start.add(start.align_offset(layout.align()));
            aligned
                .sub(header)
                .cast::<*mut u8>()
                .write_unaligned(allocation);
            aligned
        }
    }

    unsafe fn dealloc(&self, block: *mut u8, _: Layout) {
        unsafe {
            free(
                block
                    .sub(size_of::<*mut u8>())
                    .cast::<*mut u8>()
                    .read_unaligned(),
            )
        }
    }
}

#[global_allocator]
static ALLOCATOR: Allocator = Allocator;

#[panic_handler]
fn panic(_: &PanicInfo<'_>) -> ! {
    unsafe {
        let message = b"Rust application panic\r";
        write(2, message.as_ptr(), message.len());
        _exit(1)
    }
}

pub struct Args<'a>(&'a [*const c_char]);

impl<'a> Args<'a> {
    /// The OS-9 CRT supplies argc valid C string pointers until main returns.
    pub unsafe fn from_os9(argc: i16, argv: *const *const c_char) -> Self {
        Self(if argc > 1 {
            unsafe { core::slice::from_raw_parts(argv.add(1), argc as usize - 1) }
        } else {
            &[]
        })
    }

    pub fn get(&self, index: usize) -> Option<&'a [u8]> {
        self.0
            .get(index)
            .map(|&pointer| unsafe { CStr::from_ptr(pointer).to_bytes() })
    }

    pub fn iter(&self) -> impl Iterator<Item = &'a [u8]> + '_ {
        self.0
            .iter()
            .map(|&pointer| unsafe { CStr::from_ptr(pointer).to_bytes() })
    }
}

macro_rules! entry {
    ($run:path) => {
        #[unsafe(no_mangle)]
        unsafe extern "C" fn main(argc: i16, argv: *const *const core::ffi::c_char) -> i16 {
            let arguments = unsafe { $crate::support::Args::from_os9(argc, argv) };
            match $run(arguments) {
                Ok(()) => 0,
                Err(message) => $crate::support::report_error(message),
            }
        }
    };
}
pub(crate) use entry;

pub fn report_error(message: &[u8]) -> i16 {
    unsafe {
        write(2, message.as_ptr(), message.len());
        write(2, b"\r".as_ptr(), 1);
    }
    1
}

pub struct File {
    stream: NonNull<Stream>,
    after_cr: bool,
}

impl File {
    fn with_stream(stream: *mut Stream) -> Result<Self> {
        Ok(Self {
            stream: NonNull::new(stream).ok_or(b"cannot open stream" as &[u8])?,
            after_cr: false,
        })
    }

    fn open(path: &[u8], mode: &CStr) -> Result<Self> {
        if path.is_empty() || path.contains(&0) {
            return Err(b"invalid file name");
        }
        let mut name = Vec::from(path);
        name.push(0);
        Self::with_stream(unsafe { fopen(name.as_ptr().cast(), mode.as_ptr()) })
    }

    pub fn input() -> Result<Self> {
        Self::with_stream(unsafe { fdopen(0, c"rb".as_ptr()) })
    }

    pub fn keyboard() -> Result<Self> {
        let file = Self::input()?;
        // Picolibc defines _IONBF as 2.
        if unsafe { setvbuf(file.stream.as_ptr(), ptr::null_mut(), 2, 0) } != 0 {
            return Err(b"cannot configure keyboard input");
        }
        Ok(file)
    }

    pub fn on_terminal() -> bool {
        unsafe { isatty(0) > 0 && isatty(1) > 0 }
    }

    pub fn output() -> Result<Self> {
        Self::with_stream(unsafe { fdopen(1, c"wb".as_ptr()) })
    }

    pub fn read_file(path: &[u8]) -> Result<Self> {
        Self::open(path, c"rb")
    }

    pub fn create(path: &[u8]) -> Result<Self> {
        Self::open(path, c"wb")
    }

    pub fn byte(&mut self) -> Result<Option<u8>> {
        let byte = unsafe { fgetc(self.stream.as_ptr()) };
        if byte >= 0 {
            Ok(Some(byte as u8))
        } else if unsafe { ferror(self.stream.as_ptr()) } != 0 {
            Err(b"read error")
        } else {
            Ok(None)
        }
    }

    pub fn line(&mut self, output: &mut Vec<u8>) -> Result<bool> {
        output.clear();
        while let Some(byte) = self.byte()? {
            if core::mem::take(&mut self.after_cr) && byte == b'\n' {
                continue;
            }
            match byte {
                b'\r' | b'\n' => {
                    self.after_cr = byte == b'\r';
                    output.push(b'\n');
                    return Ok(true);
                }
                _ => output.push(byte),
            }
        }
        Ok(!output.is_empty())
    }

    pub fn read_exact(&mut self, buffer: &mut [u8]) -> Result {
        if unsafe { fread(buffer.as_mut_ptr(), 1, buffer.len(), self.stream.as_ptr()) }
            != buffer.len()
        {
            return Err(b"short read");
        }
        Ok(())
    }

    pub fn raw(&mut self, buffer: &[u8]) -> Result {
        if unsafe { fwrite(buffer.as_ptr(), 1, buffer.len(), self.stream.as_ptr()) } != buffer.len()
        {
            return Err(b"write error");
        }
        Ok(())
    }

    pub fn text(&mut self, text: &[u8]) -> Result {
        let mut start = 0;
        for (index, &byte) in text.iter().enumerate() {
            if byte == b'\n' {
                self.raw(&text[start..index])?;
                self.raw(b"\r")?;
                start = index + 1;
            }
        }
        self.raw(&text[start..])
    }

    pub fn finish(&mut self) -> Result {
        if unsafe { fflush(self.stream.as_ptr()) } == 0 {
            Ok(())
        } else {
            Err(b"flush error")
        }
    }

    pub fn number(&mut self, mut value: u16, width: usize, pad: u8) -> Result {
        let mut digits = [0; 5];
        let mut start = digits.len();
        loop {
            start -= 1;
            digits[start] = b'0' + (value % 10) as u8;
            value /= 10;
            if value == 0 {
                break;
            }
        }
        for _ in digits.len() - start..width {
            self.raw(&[pad])?;
        }
        self.raw(&digits[start..])
    }
}

impl Drop for File {
    fn drop(&mut self) {
        unsafe {
            fclose(self.stream.as_ptr());
        }
    }
}

pub fn strip_line(bytes: &[u8]) -> &[u8] {
    bytes.strip_suffix(b"\n").unwrap_or(bytes)
}

pub fn trim_start(mut bytes: &[u8]) -> &[u8] {
    while bytes.first().is_some_and(u8::is_ascii_whitespace) {
        bytes = &bytes[1..];
    }
    bytes
}

pub fn find_from(haystack: &[u8], needle: &[u8], start: usize) -> Option<usize> {
    if needle.is_empty() || start > haystack.len() {
        return None;
    }
    haystack[start..]
        .windows(needle.len())
        .position(|part| part == needle)
        .map(|index| start + index)
}

pub fn date() -> Result<[u8; 6]> {
    #[cfg(os9_fixture_clock)]
    return Ok([126, 11, 26, 13, 45, 6]);

    #[cfg(not(os9_fixture_clock))]
    {
        let mut buffer = [0; 6];
        if unsafe { _os_getime(buffer.as_mut_ptr()) } == 0 {
            Ok(buffer)
        } else {
            Err(b"clock error")
        }
    }
}
