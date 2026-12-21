//! NTSC CoCo 1/2 Wobblemode with a 48-line PMODE4 footer.
#![doc = "Compile the matching `asm/wobble_console.S` with the application. It fixes the SAM page, footer and staging addresses. The raster owns the keyboard PIA and can schedule the optional DAC mixer."]

unsafe extern "C" {
    fn tiny_wobble_start();
    fn tiny_wobble_hold();
    fn tiny_wobble_blank();
    fn tiny_wobble_stop();
    fn tiny_wobble_tick() -> u8;
    fn tiny_footer_queue(rows: *const u16);
    fn tiny_music_start();
}

pub struct WobbleDisplay {
    running: bool,
    held: bool,
}

impl WobbleDisplay {
    /// # Safety
    /// Claim once with exclusive SAM, keyboard PIA and DAC access. The caller
    /// must reserve the fixed scene and footer storage at $0FE0..$2800
    /// and the staging row at $2840..$2860 if using the narrated handoff.
    /// Initialize these buffers before presenting, and call `close` before
    /// transferring control back to the firmware.
    pub unsafe fn claim() -> Self {
        Self { running: false, held: false }
    }

    pub fn running(&self) -> bool {
        self.running
    }

    pub fn held(&self) -> bool {
        self.held
    }

    pub fn active(&self) -> bool {
        self.running && !self.held
    }

    // The raster holds the last image and pauses the DAC before disk I/O.
    pub fn hold_for_io(&mut self) {
        if self.active() {
            // SAFETY: The active raster owns the SAM, PIA and DAC.
            unsafe { tiny_wobble_hold(); }
            self.held = true;
        }
    }

    pub fn blank_held_field(&mut self) {
        debug_assert!(self.held);
        // SAFETY: The field is held and its footer can be replaced.
        unsafe { tiny_wobble_blank(); }
    }

    // Restarting a held field lets the native raster resume the DAC at
    // its scheduled point after the footer has been published.
    pub fn present(&mut self) {
        if !self.active() {
            // SAFETY: The caller has initialized the reserved video buffers.
            unsafe { tiny_wobble_start(); }
            self.running = true;
            self.held = false;
        }
    }

    /// Queue four addresses of seven-scanline, 32-byte-wide text images.
    /// The raster copies the rows during its next visible scene.
    ///
    /// # Safety
    /// The display must be active. The four words must be readable now.
    /// Their image storage must be initialized, disjoint from the visible
    /// footer, and remain readable until copied or the display is held.
    #[inline]
    pub unsafe fn queue_footer_rows(&mut self, rows: *const u16) {
        unsafe { tiny_footer_queue(rows); }
    }

    pub fn tick(&mut self) -> u8 {
        debug_assert!(self.active());
        // SAFETY: The active raster has exclusive access to video and input.
        unsafe { tiny_wobble_tick() }
    }

    /// Start the score linked with the optional EBDT mixer assembly.
    pub fn start_score(&mut self) {
        debug_assert!(self.active());
        // SAFETY: The title field already owns the DAC.
        unsafe { tiny_music_start(); }
    }

    pub fn close(&mut self) {
        if self.running {
            // SAFETY: This is the owner that started the presentation. The
            // native shutdown stops the DAC and restores BASIC video and input.
            unsafe { tiny_wobble_stop(); }
            self.running = false;
            self.held = false;
        }
    }
}
