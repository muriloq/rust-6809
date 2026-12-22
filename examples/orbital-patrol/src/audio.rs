//! Short DAC bursts leave the PIA available for keyboard scans and VSYNC.
use coco_runtime::basic::Firmware;
use crate::game::{Game, SHOT_SOUND, HIT_SOUND, ESCAPE_SOUND};

unsafe extern "C" {
    fn orbital_pcm_burst(samples: *const u8);
}

const SIZE: usize = 48;
const STEPS: [u16; 8] = [18, 21, 24, 28, 32, 38, 45, 53];

const fn tone(step: u16) -> [u8; SIZE + 1] {
    let mut bytes = [0; SIZE + 1];
    let mut phase = 0u16;
    let mut i = 0;
    while i < SIZE {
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
        let high = if kind == HIT_SOUND { noise & 1 != 0 } else { phase & 128 != 0 };
        bytes[i] = if high { 32 + amplitude } else { 32 - amplitude };
        i += 1;
    }
    bytes[i - 1] = 32;
    bytes
}

static NOTES: [[u8; SIZE + 1]; 8] = [
    tone(STEPS[0]), tone(STEPS[1]), tone(STEPS[2]), tone(STEPS[3]),
    tone(STEPS[4]), tone(STEPS[5]), tone(STEPS[6]), tone(STEPS[7]),
];
static SHOT: [u8; SIZE + 1] = effect(SHOT_SOUND);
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
        // 48 valid 6-bit samples followed by a zero terminator.
        if let Some(pitch) = note {
            unsafe { orbital_pcm_burst(NOTES[usize::from(pitch)].as_ptr()); }
            self.last_note = Some(pitch);
        }
        for (flag, pcm) in [(SHOT_SOUND, &SHOT), (HIT_SOUND, &HIT), (ESCAPE_SOUND, &ESCAPE)] {
            if game.sound & flag != 0 {
                unsafe { orbital_pcm_burst(pcm.as_ptr()); }
            }
        }
        game.sound | if note.is_some() { 8 } else { 0 }
    }
}

const MARS: &[u8] = include_bytes!("../generated/mars.bin");

struct MusicVoice {
    window: [u8; 256],
    input: usize,
    remaining: u8,
    distance: u8,
    copying: bool,
    cursor: u8,
    hold: u8,
    step: u16,
}

impl MusicVoice {
    const fn new() -> Self {
        Self {
            window: [0; 256], input: 0, remaining: 0, distance: 0,
            copying: false, cursor: 0, hold: 0, step: 0,
        }
    }

    fn rewind(&mut self, input: usize) {
        self.input = input;
        self.remaining = 0;
        self.cursor = 0;
        self.hold = 0;
        self.step = 0;
    }

    fn byte(&mut self) -> u8 {
        if self.remaining == 0 {
            let command = MARS[self.input];
            self.input += 1;
            self.copying = command >= 128;
            self.remaining = if self.copying { (command & 127) + 3 } else { command + 1 };
            if self.copying {
                self.distance = MARS[self.input];
                self.input += 1;
            }
        }
        let value = if self.copying {
            self.window[usize::from(self.cursor.wrapping_sub(self.distance))]
        } else {
            let value = MARS[self.input];
            self.input += 1;
            value
        };
        self.window[usize::from(self.cursor)] = value;
        self.cursor = self.cursor.wrapping_add(1);
        self.remaining -= 1;
        value
    }

    fn update(&mut self) -> bool {
        if self.hold == 0 {
            self.hold = self.byte();
            if self.hold == 0 { return false; }
            self.step = u16::from_be_bytes([self.byte(), self.byte()]);
        }
        self.hold -= 1;
        true
    }
}

unsafe extern "C" {
    fn orbital_menu_mix(packet: *mut u16);
}

pub struct MenuMusic {
    bass: MusicVoice,
    lead: MusicVoice,
    packet: [u16; 4],
    playing: bool,
    half: bool,
}

impl MenuMusic {
    pub const fn new() -> Self {
        Self {
            bass: MusicVoice::new(), lead: MusicVoice::new(),
            packet: [0; 4], playing: false, half: false,
        }
    }

    pub fn stop(&mut self) {
        self.playing = false;
    }

    fn rewind(&mut self) {
        let split = usize::from(u16::from_be_bytes([MARS[0], MARS[1]]));
        self.bass.rewind(2);
        self.lead.rewind(2 + split);
        self.packet = [0x4000, 0x4000, 0, 0];
        self.half = false;
        self.playing = true;
    }

    #[inline(never)]
    pub fn tick(&mut self, firmware: &mut Firmware) -> u8 {
        if !self.playing { self.rewind(); }
        if !self.half {
            if !self.bass.update() || !self.lead.update() {
                self.rewind();
                self.bass.update();
                self.lead.update();
            }
            for (i, step) in [self.bass.step, self.lead.step].into_iter().enumerate() {
                self.packet[2+i] = step;
                if step == 0 { self.packet[i] = 0x4000; }
            }
        }
        self.half = !self.half;
        let _dac = firmware.audio();
        // The mixer only reads the two steps and updates their two phases.
        unsafe { orbital_menu_mix(self.packet.as_mut_ptr()); }
        16
    }
}
