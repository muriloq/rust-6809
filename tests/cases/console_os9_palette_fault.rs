pub fn run(change_after_open: u16, _: u16, _: u16) -> u32 {
    #[cfg(target_os = "os9")]
    {
        use coco_runtime::fs::{File, OpenOptions};
        use coco_video::{ColorSet, DisplayConfig, Error, Mode, VideoMemory};
        use coco_video::os9::{Os9Display, Os9Level};

        fn terminal() -> Option<File> {
            OpenOptions::new().read(true).write(true).open("/term").ok()
        }

        let Some(file) = terminal() else { return 1; };
        let mode = Mode::Pmode0;
        let level = Os9Level::One;
        let primary = DisplayConfig::default();
        if change_after_open == 0 {
            let config = DisplayConfig { color_set: ColorSet::Alternate };
            // SAFETY: This private boot owns /term in alpha mode.
            let opened = unsafe { Os9Display::open(file, mode, level, config) };
            if !matches!(opened, Err(Error::Io(_))) { return 2; }
        } else {
            // SAFETY: This private boot owns /term in alpha mode.
            let Ok(mut display) = (unsafe { Os9Display::open(file, mode, level, primary) }) else {
                return 3;
            };
            if !matches!(display.set_color_set(ColorSet::Alternate), Err(Error::Io(_))) {
                return 4;
            }
            if !matches!(display.memory(), Err(Error::Closed))
                || !matches!(display.memory_mut(), Err(Error::Closed))
            {
                return 5;
            }
            if display.close().is_err() || display.close().is_err() { return 6; }
        }

        let Some(file) = terminal() else { return 7; };
        // SAFETY: The previous guard must have restored alpha mode and released
        // its resources. This is the same exclusive device.
        let Ok(mut reopened) = (unsafe { Os9Display::open(file, mode, level, primary) }) else {
            return 8;
        };
        if reopened.memory().map(|m| m.len()) != Ok(mode.bytes()) { return 9; }
        if reopened.close().is_err() { return 10; }
    }
    let _ = change_after_open;
    0x4f533943
}
