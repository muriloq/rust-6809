//! Short DAC bursts leave the PIA available for keyboard scans and VSYNC.
use coco_runtime::{basic::{Audio, Firmware}, critical};
use crate::game::{Game, State, HIT_SOUND, ESCAPE_SOUND, SHIELD_SOUND, DEATH_SOUND};

unsafe extern "C" {
    fn orbital_pcm_burst(samples: *const u8);
    fn orbital_tone_burst(packet: *const u8);
}

const SIZE: usize = 48;
const STEPS: [u8; 8] = [18, 21, 24, 28, 32, 38, 45, 53];

const fn effect(kind: u8) -> [u8; SIZE + 1] {
    let mut bytes = [0; SIZE + 1];
    let mut phase = 0u16;
    let mut noise = 0x531du16;
    let mut i = 0;
    while i < SIZE {
        let amplitude = 1 + ((SIZE - i) / 4) as u8;
        phase += if kind == ESCAPE_SOUND { 70 - i as u16 } else { 42 + i as u16 * 2 };
        noise = (noise >> 1) ^ (0xb400 * (noise & 1));
        let high = if kind == HIT_SOUND || kind == DEATH_SOUND { noise & 1 != 0 } else { phase & 128 != 0 };
        bytes[i] = if high { 32 + amplitude } else { 32 - amplitude };
        i += 1;
    }
    bytes[i - 1] = 32;
    bytes
}

static DEATH: [u8; SIZE + 1] = effect(DEATH_SOUND);
static HIT: [u8; SIZE + 1] = effect(HIT_SOUND);
static ESCAPE: [u8; SIZE + 1] = effect(ESCAPE_SOUND);

pub struct Sound {
    last_note: Option<u8>,
}

impl Sound {
    pub const fn new() -> Self { Self { last_note: None } }

    #[inline(never)]
    pub fn tick(&mut self, firmware: &mut Firmware, game: &Game) -> u8 {
        let note = game.pitch.filter(|_| game.ticks & 3 == 0 || self.last_note != game.pitch);
        if game.pitch.is_none() { self.last_note = None; }
        let fanfare = game.fanfare_step();
        if game.sound == 0 && note.is_none() && fanfare == 0 { return 0; }
        let _dac = firmware.audio();
        if fanfare != 0 {
            unsafe { orbital_tone_burst([fanfare, 80].as_ptr()); }
            return 8;
        }
        if let Some(pitch) = note {
            let samples = if game.state == State::Refill { SIZE as u8 } else { 18 };
            unsafe { orbital_tone_burst([STEPS[usize::from(pitch)], samples].as_ptr()); }
            self.last_note = note;
        }
        if game.sound & SHIELD_SOUND != 0 {
            unsafe { orbital_tone_burst([72, SIZE as u8].as_ptr()); }
        }
        for (flag, pcm) in [(HIT_SOUND, &HIT), (ESCAPE_SOUND, &ESCAPE), (DEATH_SOUND, &DEATH)] {
            if game.sound & flag != 0 {
                unsafe { orbital_pcm_burst(pcm.as_ptr()); }
            }
        }
        game.sound | if note.is_some() { 8 } else { 0 }
    }
}


unsafe extern "C" {
    fn orbital_menu_prepare(packet: *mut u16);
    fn orbital_menu_mix(packet: *mut u16);
}

const MENU_WORDS: usize = if cfg!(feature = "triangle-music") { 18 } else { 5 };

pub struct MenuMusic([u16; MENU_WORDS]);

impl MenuMusic {
    pub const fn new() -> Self { Self([0; MENU_WORDS]) }

    pub fn prepare(&mut self) {
        // The native sequencer owns the whole packet for the lifetime of this call.
        unsafe { orbital_menu_prepare(self.0.as_mut_ptr()); }
    }

    #[inline(never)]
    pub fn tick(&mut self, _: &mut Audio<'_>) {
        // With interrupts masked the mixer owns the field sync flag.
        critical::with(|_| unsafe { orbital_menu_mix(self.0.as_mut_ptr()); });
    }
}
