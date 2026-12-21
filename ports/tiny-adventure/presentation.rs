//! Goblin owns the SAM, keyboard PIA and DAC as one presentation driver.
//! The native raster schedules the mixer during each field and its I/O holds.

unsafe extern "C" {
    fn tiny_wobble_start();
    fn tiny_wobble_hold();
    fn tiny_wobble_blank();
    fn tiny_wobble_stop();
    fn tiny_wobble_tick() -> u8;
    fn tiny_music_start();
    fn tiny_music_stop();
}

pub(super) struct Presentation {
    running: bool,
    held: bool,
}

impl Presentation {
    /// # Safety
    /// Claim once from the stack trampoline. The loader must have reserved
    /// the low video buffers and granted exclusive SAM, PIA and DAC access.
    /// The owner must stop presentation before returning to BASIC.
    pub(super) unsafe fn claim() -> Self {
        Self { running: false, held: false }
    }

    pub(super) fn running(&self) -> bool {
        self.running
    }

    pub(super) fn held(&self) -> bool {
        self.held
    }

    pub(super) fn active(&self) -> bool {
        self.running && !self.held
    }

    // The raster holds the last image and pauses the DAC before disk I/O.
    pub(super) fn hold_for_io(&mut self) {
        if self.active() {
            // SAFETY: The active raster owns the SAM, PIA and DAC.
            unsafe { tiny_wobble_hold(); }
            self.held = true;
        }
    }

    pub(super) fn blank_held_field(&mut self) {
        debug_assert!(self.held);
        // SAFETY: The field is held and its footer can be replaced.
        unsafe { tiny_wobble_blank(); }
    }

    // Restarting a held field lets the native raster resume the DAC at
    // its scheduled point after the footer has been published.
    pub(super) fn present(&mut self) {
        if !self.active() {
            // SAFETY: The caller has initialized the reserved video buffers.
            unsafe { tiny_wobble_start(); }
            self.running = true;
            self.held = false;
        }
    }

    pub(super) fn tick(&mut self) -> u8 {
        debug_assert!(self.active());
        // SAFETY: The active raster has exclusive access to video and input.
        unsafe { tiny_wobble_tick() }
    }

    pub(super) fn start_score(&mut self) {
        debug_assert!(self.active());
        // SAFETY: The title field already owns the DAC.
        unsafe { tiny_music_start(); }
    }

    pub(super) fn stop_score(&mut self) {
        debug_assert!(self.held);
        // SAFETY: The held driver owns the DAC until the title is published.
        unsafe { tiny_music_stop(); }
    }

    pub(super) fn close(&mut self) {
        if self.running {
            // SAFETY: This is the owner that started the presentation. The
            // native shutdown stops the DAC and restores BASIC video and input.
            unsafe { tiny_wobble_stop(); }
            self.running = false;
        }
    }
}
