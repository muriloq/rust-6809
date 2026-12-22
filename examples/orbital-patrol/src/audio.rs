//! Short DAC bursts leave the PIA available for keyboard scans and VSYNC.
use coco_runtime::{basic::{Audio, Firmware}, critical};
use crate::game::{Game, HIT_SOUND, ESCAPE_SOUND, SHIELD_SOUND, DEATH_SOUND};

unsafe extern "C" {
    fn orbital_pcm_burst(samples: *const u8);
}

const SIZE: usize = 48;
const STEPS: [u16; 8] = [18, 21, 24, 28, 32, 38, 45, 53];

const fn tone<const N: usize>(step: u16) -> [u8; N] {
    let mut bytes = [0; N];
    let mut phase = 0u16;
    let mut i = 0;
    while i < N - 1 {
        phase += step;
        bytes[i] = if phase & 128 == 0 { 38 } else { 26 };
        i += 1;
    }
    bytes[i - 1] = 32;
    bytes
}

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

static RECHARGE: [[u8; SIZE + 1]; 8] = [
    tone(STEPS[0]), tone(STEPS[1]), tone(STEPS[2]), tone(STEPS[3]),
    tone(STEPS[4]), tone(STEPS[5]), tone(STEPS[6]), tone(STEPS[7]),
];
static ENEMY_NOTES: [[u8; 19]; 8] = [
    tone(STEPS[0]), tone(STEPS[1]), tone(STEPS[2]), tone(STEPS[3]),
    tone(STEPS[4]), tone(STEPS[5]), tone(STEPS[6]), tone(STEPS[7]),
];
static SHIELD: [u8; SIZE + 1] = tone(72);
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
        if game.sound == 0 && note.is_none() { return 0; }
        let _dac = firmware.audio();
        // The guard owns and restores the analog mux. Each buffer contains
        // a bounded run of 6-bit samples followed by a zero terminator.
        if let Some(pitch) = note {
            let pitch = usize::from(pitch);
            let pcm = if game.state == crate::game::State::Refill {
                RECHARGE[pitch].as_ptr()
            } else {
                ENEMY_NOTES[pitch].as_ptr()
            };
            unsafe { orbital_pcm_burst(pcm); }
            self.last_note = note;
        }
        for (flag, pcm) in [(HIT_SOUND, &HIT), (ESCAPE_SOUND, &ESCAPE),
                            (SHIELD_SOUND, &SHIELD), (DEATH_SOUND, &DEATH)] {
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

const MENU_WORDS: usize = if cfg!(feature = "triangle-music") { 21 } else { 5 };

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
