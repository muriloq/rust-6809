//! Connects the game rules to the CoCo's keyboard, graphics and video crates.
use coco_graphics::Index2;
#[cfg(not(feature="sg24"))]
use coco_graphics::font::Font;
use coco_runtime::{basic::Firmware, critical, hardware};
use coco_video::{VideoMemory, hdb::{DoubleBuffer, Machine, VideoState}};
use crate::{
    audio::{MenuMusic, Sound},
    blit::{self,Cache},
    decimal::decimal,
    effects, lettering, screen,
    regions::{Bounds,Regions},
    game::{Enemy, Game, Input, Point, State, HUD_Y, SG, ROW_REPEAT, BOSS_KIND, BOSS_HEIGHT, BOSS_WIDTH, SHIP_HEIGHT, SHIP_WIDTH, SHIP_Y, SHIELD_HEIGHT, ENEMY_SHOT_HEIGHT},
    scores::{Score, Table, mailbox},
};

const GREEN: Index2 = Index2::new(0).unwrap();
const YELLOW: Index2 = Index2::new(1).unwrap();
const BLUE: Index2 = Index2::new(2).unwrap();
const RED: Index2 = Index2::new(3).unwrap();
const SAVING: u8 = 2;

#[cfg(not(feature = "pmode4"))]
const ART: &[u8; if SG { 4864 } else { 2304 }] = include_bytes!(concat!(env!("OUT_DIR"),"/art.bin"));
#[cfg(feature = "pmode4")]
unsafe extern "C" {
    static mut orbital_pmode4_art: [u8; 2304];
    fn orbital_pmode4_planet(destination: *mut u8);
}

#[inline(never)]
fn actor_art(kind: u8, pose: u8) -> &'static [u8] {
    let stride = if SG { 128 } else { 64 };
    let (base, frame) = match kind {
        6 => (24 * stride, 4 * stride),
        7 => (36 * stride, stride),
        _ => (usize::from(kind) * 4 * stride, stride),
    };
    let pose = pose & 3;
    let pose = if kind == 6 && pose == 3 { 1 } else { pose };
    let offset = base + usize::from(pose) * frame;
    // The trampoline adjusts the packed PMODE 4 art before it calls Rust.
    #[cfg(feature = "pmode4")]
    let art = unsafe { &*core::ptr::addr_of!(orbital_pmode4_art) };
    #[cfg(not(feature = "pmode4"))]
    let art = ART;
    &art[offset..offset + frame]
}

fn enemy_art(enemy: Enemy) -> &'static [u8] {
    let stride = usize::from(enemy.size / 4);
    let start = usize::from(enemy.row_start) * stride;
    let end = start + usize::from(enemy.height / ROW_REPEAT) * stride;
    &actor_art(enemy.kind, enemy.pose)[start..end]
}

fn kaiju_art(pose: u8) -> &'static [u8] {
    let frame = [0, 1, 2, 1][usize::from(pose & 3)];
    // Three validated 24×24 packed poses in the resource loaded by BASIC.
    unsafe { core::slice::from_raw_parts((0x4540 + frame * 144) as *const u8, 144) }
}

fn first_opaque(enemy: Enemy, x: i16, top: i16, bottom: i16) -> Option<i16> {
    // The sweep is already clipped to the enemy. All screen rows copied
    // from the same source row share an opacity test.
    let x = (x - enemy.origin.x) as u8;
    let scale = u8::from(enemy.kind == BOSS_KIND);
    let x = x >> scale;
    let first = ((top - enemy.origin.y) as u8 >> scale) / ROW_REPEAT;
    let last = ((bottom - enemy.origin.y) as u8 >> scale) / ROW_REPEAT;
    let (art, stride) = if enemy.kind == BOSS_KIND {
        (kaiju_art(enemy.pose), 6)
    } else {
        (enemy_art(enemy), usize::from(enemy.size / 4))
    };
    for row in (first..=last).rev() {
        let byte = art[usize::from(row) * stride + usize::from(x / 4)];
        if screen::occupied(byte, x) {
            let last_y = enemy.origin.y + i16::from(((row + 1) * ROW_REPEAT) << scale) - 1;
            return Some(last_y.min(bottom));
        }
    }
    None
}

#[derive(Clone, Copy, Default)]
struct Keys([u8;9]);

unsafe extern "C"{
    fn orbital_joystick_buttons()->u8;
    fn orbital_joystick_axes()->u8;
}

impl Keys {
    #[inline(never)]
    fn scan() -> Self {
        let mut keys = Self::default();
        // The game owns PIA0. The raw scan restores the shared mux selects.
        unsafe { hardware::scan_keyboard(|column,rows| {
            keys.0[usize::from(column)] = rows;
            false
        }); }
        // Native polling restores the keyboard strobe and arms fired ports.
        let fire = unsafe { orbital_joystick_buttons() };
        keys.0[8] = fire;
        // Right-port fire pulls row zero low in every column.
        let letter_rows = !(fire & 1);
        keys.0[1] &= letter_rows;
        keys.0[4] &= letter_rows;
        keys
    }

    fn held(self, column: usize, row: u8) -> bool {
        self.0[column] & (1<<row) != 0
    }

    fn pressed(self, before: Self, column: usize, row: u8) -> bool {
        self.held(column,row) && !before.held(column,row)
    }

    fn break_pressed(self, before: Self) -> bool {
        // Z, Space and Shift can form the other corners of a phantom Break.
        self.pressed(before, 2, 6) && !(self.held(2, 3) && self.held(7, 3) && self.held(7, 6))
    }

    fn letter(self, before: Self) -> Option<u8> {
        // Joystick fire shares keyboard row inputs; do not enter phantom
        // letters while a fire button is pulling those inputs low.
        if self.0[8]!=0{return None;}
        for letter in 1..=26 {
            if self.pressed(before,usize::from(letter&7),letter>>3) {
                return Some(b'@'+letter);
            }
        }
        None
    }

    fn controls(self) -> Input {
        crate::input::controls(Input {
            left: self.held(5,3) || self.held(1,0),
            right: self.held(6,3) || self.held(4,0),
            shield: self.held(4,3) || self.held(3,2),
        },unsafe{orbital_joystick_axes()},self.0[8]!=0)
    }

    fn start_pressed(self,before:Self)->bool{
        self.pressed(before,7,3)||(self.0[8]!=0&&before.0[8]==0)
    }
}

#[derive(Clone, Copy, Default)]
struct Page {
    previous: [Bounds;4],
    objects: Regions,
    initials: u32,
    screen: u8,
    energy: u8,
    score: u32,
    ship: u16,
}

fn text(memory:&mut[u8],x:Option<u8>,y:u8,value:&[u8],color:Index2) {
    #[cfg(feature="sg24")]
    lettering::sg_paint(memory,value,x.map(|x|x/2),y,color.value(),2);
    #[cfg(not(feature="sg24"))]
    lettering::paint(memory,value,x,y,if screen::ARTIFACT { 3 } else { screen::bitmap_ink(color.value()) });
}

/// These HUD and projectile rectangles are already clipped. Work in packed
/// groups and preserve the neighbouring pixels in the first and last byte.
#[inline(never)]
fn rect(memory: &mut [u8], x:u8,y:u8,width:u8,height:u8,color:Index2) {
    if screen::SG {
        let last=(x+width).div_ceil(2);
        for row in y..y+height { screen::sg_span(memory,row,x/2,last,color.value()); }
        return;
    }
    let end = x + width - 1;
    let left = usize::from(x >> 2);
    let right = usize::from(end >> 2);
    let ink = screen::bitmap_ink(color.value())*0x55;
    let first = [0xff,0x3f,0x0f,0x03][usize::from(x&3)];
    let last = [0xc0,0xf0,0xfc,0xff][usize::from(end&3)];
    for row in y..y+height {
        let offset = usize::from(row)*32;
        let first_index = offset+left;
        let last_index = offset+right;
        if left==right {
            let mask = first&last;
            memory[first_index] = (memory[first_index]&!mask)|(ink&mask);
        } else {
            memory[first_index] = (memory[first_index]&!first)|(ink&first);
            memory[first_index+1..last_index].fill(ink);
            memory[last_index] = (memory[last_index]&!last)|(ink&last);
        }
    }
}

fn score_text(memory: &mut [u8], x: Option<u8>, y: u8, value: &[u8], color: Index2) {
    #[cfg(not(feature = "sg24"))]
    if screen::ARTIFACT {
        lettering::paint(memory, value, x, y, screen::bitmap_ink(color.value()));
        return;
    }
    text(memory, x, y, value, color);
}

fn start_prompt(memory: &mut [u8], y: u8) {
    if screen::SG {
        text(memory, None, y, b"Press Space", GREEN);
        text(memory, None, y + 11, b"to Begin", GREEN);
    } else {
        score_text(memory, None, y, b"Press Space to Begin", BLUE);
    }
}

fn title(memory:&mut[u8],game:&Game,table:Table,status:u8) {
    if game.state == State::Title {
        #[cfg(not(feature="sg24"))]
        {
            let font=Font::new(&lettering::TITLE_FONT,b'A',4,8).unwrap();
            let ink = screen::bitmap_ink(if screen::ARTIFACT { RED.value() } else { YELLOW.value() });
            lettering::label(memory,&font,b"ORBITAL PATROL",None,17,ink,2);
            start_prompt(memory, 43);
            score_text(memory, None, 161, b"Music: Mars,", YELLOW);
            score_text(memory, None, 171, b"the Bringer of War", YELLOW);
            score_text(memory, None, 181, b"by G. Holst", YELLOW);
        }
        #[cfg(feature="sg24")]
        {
            lettering::sg_paint(memory,b"ORBITAL PATROL",None,13,YELLOW.value(),3);
            start_prompt(memory, 38);
        }
    } else {
        score_text(memory,None,23,b"Game Over",RED);
        let mut score=*b"Score 000000";
        decimal(game.score,&mut score[6..]);
        score_text(memory,None,40,&score,BLUE);
    }
    score_text(memory,None,62,b"High Scores",BLUE);
    for (i,entry) in table.0.iter().enumerate() {
        let mut row=*b"1. --- ------";
        row[0]+=i as u8;
        row[3..6].copy_from_slice(&entry.initials);
        if entry.points!=0 { decimal(entry.points,&mut row[7..]); }
        score_text(memory,Some(25),77+i as u8*if screen::SG {11}else{9},&row,BLUE);
    }
    if game.state==State::Initials {
        text(memory,None,149,b"Enter to save",BLUE);
    } else if status==SAVING {
        text(memory,None,138,if screen::SG { b"Saving score..." } else { b"Saving high score..." },BLUE);
    } else if game.state==State::Over {
        start_prompt(memory, if screen::SG { 134 } else { 138 });
    }
    if status==mailbox::SESSION_ONLY {
        let y = if !screen::SG && game.state == State::Title { 142 } else { 162 };
        text(memory,None,y,if screen::SG { b"RAM record only" } else { b"Record in RAM only" },RED);
    }
}

fn initial_line(memory: &mut [u8], initials: [u8; 3], len: u8, changed: bool) {
    let (label_x, field_x) = if SG { (20, 84) } else { (30, 84) };
    if changed {
        text(memory, Some(label_x), 134, b"Initials", RED);
    }
    blit::clear(memory, field_x / 4, 29, 134, 144);
    let mut name = *b"___";
    let entered = usize::from(len);
    name[..entered].copy_from_slice(&initials[..entered]);
    text(memory, Some(field_x), 134, &name, RED);
}

fn summary(memory:&mut[u8],game:&Game) {
    let mut wave = *b"Wave 00";
    decimal(u32::from(game.wave) + 1, &mut wave[5..]);
    text(memory, None, 49, &wave, BLUE);
    let mut hit=*b"Hits 00000/00000";
    decimal(u32::from(game.hits),&mut hit[5..10]);
    decimal(u32::from(game.total()),&mut hit[11..]);
    text(memory,None,65,&hit,BLUE);
    let mut bonus=*b"Bonus 000";
    decimal(u32::from(game.bonus),&mut bonus[6..]);
    text(memory,None,81,&bonus,BLUE);
}

#[inline(never)]
fn medal_glyph(memory: &mut [u8], x: u8, mut mask: u16, ink: Index2) {
    for row in (0..5).rev() {
        for bit in (0..3).rev() {
            if mask & 1 != 0 { rect(memory, x + bit, HUD_Y as u8 + row, 1, 1, ink); }
            mask >>= 1;
        }
    }
}

fn lap_label(memory: &mut [u8], game: &Game) {
    let lap = game.lap_display();
    let label = [b'L', b'0' + lap / 10, b'0' + lap % 10];
    #[cfg(feature = "sg24")]
    lettering::sg_paint(memory, &label, Some(53), HUD_Y as u8 + 6, BLUE.value(), 1);
    #[cfg(not(feature = "sg24"))]
    score_text(memory, Some(105), HUD_Y as u8 + 5, &label, BLUE);
    if game.medals() != 0 {
        let ink = if screen::ARTIFACT { RED } else { YELLOW };
        if SG {
            rect(memory,104,HUD_Y as u8,5,2,ink);
            rect(memory,105,HUD_Y as u8 + 2,3,2,ink);
        } else {
            medal_glyph(memory, 105, 0o56465, ink);
        }
        if game.medals() > 1 {
            const DIGITS: [u16; 10] = [
                0o75557, 0o26227, 0o71747, 0o71717, 0o55711,
                0o74717, 0o74757, 0o71222, 0o75757, 0o75717,
            ];
            let mut count = *b"000";
            decimal(u32::from(game.medals()).min(999), &mut count);
            for (column, digit) in count.into_iter().enumerate() {
                medal_glyph(memory, 111 + column as u8 * 4, DIGITS[usize::from(digit - b'0')], ink);
            }
        }
    }
}

fn hud(memory:&mut[u8],game:&Game,changed:bool,previous_score:u32) -> u8 {
    let score_changed=previous_score!=game.score;
    let mut copy_left=0;
    if changed || score_changed {
        let mut row = *b"Score 000000";
        decimal(game.score,&mut row[6..]);
        #[cfg(not(feature="sg24"))]
        if !changed {
            let mut first=crate::hud::first_changed(previous_score,&row[6..]);
            // Odd digit positions start on a packed-byte boundary. Include
            // one earlier digit when needed so clearing cannot damage it.
            if first!=0 && first&1==0 {first-=1;}
            let x=lettering::SCORE_DIGITS_X+first*6;
            if first<6 {
                blit::clear(memory,x/4,19,HUD_Y as u8+2,HUD_Y as u8+9);
                score_text(memory,Some(x),HUD_Y as u8+2,&row[6+usize::from(first)..],BLUE);
            }
            copy_left=x/4;
        } else {
            blit::clear(memory,0,32,HUD_Y as u8,HUD_Y as u8+10);
            score_text(memory,Some(4),HUD_Y as u8+2,&row,BLUE);
            lap_label(memory, game);
            copy_left=lettering::SCORE_DIGITS_X/4;
        }
        #[cfg(feature="sg24")]
        {
            blit::clear(memory,0,32,HUD_Y as u8,HUD_Y as u8+10);
            score_text(memory,Some(4),HUD_Y as u8+2,&row,BLUE);
            lap_label(memory, game);
        }
    }
    if changed {
        rect(memory,12,HUD_Y as u8+13,104,7,BLUE);
        let earth = &mut memory[(HUD_Y as usize + 20) * 32..];
        #[cfg(feature = "pmode4")]
        unsafe { orbital_pmode4_planet(earth.as_mut_ptr()); }
        #[cfg(not(feature = "pmode4"))]
        earth.copy_from_slice(include_bytes!(concat!(env!("OUT_DIR"), "/earth.bin")));
    }
    rect(memory,14,HUD_Y as u8+14,100,5,GREEN);
    if game.energy != 0 {
        let gain = if game.state == State::Refill { game.recovered() } else { 0 };
        let base = game.energy - gain;
        if base != 0 { rect(memory,14,HUD_Y as u8+14,base,5,RED); }
        if gain != 0 { rect(memory,14+base,HUD_Y as u8+14,gain,5,YELLOW); }
        if game.state == State::Refill {
            blit::clear(memory,0,32,97,107);
            let mut recovery = *b"Energy +00";
            recovery[8] += gain / 10;
            recovery[9] += gain % 10;
            text(memory,None,97,&recovery,YELLOW);
        }
    }
    copy_left
}

#[inline(never)]
fn draw_shot(memory: &mut [u8], at: Point, height: i16, ink_index: u8) {
    let (keep, ink) = if screen::SG {
        let half = if at.x & 2 == 0 { 10 } else { 5 };
        (15, 0x80 | (screen::sprite_sg_ink(1) << 4) | half)
    } else {
        let shift = [6, 4, 2, 0][usize::from(at.x as u8 & 3)];
        (!(3 << shift), screen::sprite_ink(ink_index) << shift)
    };
    let offset = at.y as usize*32+at.x as usize/4;
    // The game accepts only nonnegative playfield coordinates and keeps
    // the whole projectile in the playfield.
    let page = memory.as_mut_ptr();
    unsafe {
        for dy in 0..height as usize {
            let pixel = page.add(offset + dy * 32);
            *pixel = (*pixel & keep) | ink;
        }
    }
}

unsafe extern "C" {
    fn orbital_shield_0(destination: *mut u8);
    fn orbital_shield_1(destination: *mut u8);
    #[cfg(not(feature = "sg24"))]
    fn orbital_shield_2(destination: *mut u8);
    #[cfg(not(feature = "sg24"))]
    fn orbital_shield_3(destination: *mut u8);
}

fn draw_shield(memory: &mut [u8], at: Point) {
    let offset = at.y as usize * 32 + at.x as usize / 4;
    let phase = at.x & 3;
    // The shield fits in the ship's horizontal bounds and the eight rows
    // immediately above it. Each kernel changes only those packed pixels.
    unsafe {
        let destination = memory.as_mut_ptr().add(offset);
        #[cfg(feature = "sg24")]
        match phase / 2 {
            0 => orbital_shield_0(destination),
            _ => orbital_shield_1(destination),
        }
        #[cfg(not(feature = "sg24"))]
        match phase {
            0 => orbital_shield_0(destination),
            1 => orbital_shield_1(destination),
            2 => orbital_shield_2(destination),
            _ => orbital_shield_3(destination),
        }
    }
}

fn draw(memory:&mut[u8],page:&mut Page,cache:&mut Cache,game:&Game,table:Table,initials:[u8;3],len:u8,status:u8) -> u8 {
    let screen = game.state as u8 + 1;
    let changed = page.screen != screen;
    if changed {
        blit::clear(memory,0,32,0,192);
    }
    page.screen=screen;
    if matches!(game.state, State::Warning | State::Victory) {
        if changed {
            let (top, bottom) = if game.state == State::Warning {
                (&b"WARNING!!"[..], &b"KAIJU APPROACHING!!"[..])
            } else {
                (&b"CONGRATULATIONS!"[..], &b"PROCEED TO NEXT WAVE!"[..])
            };
            score_text(memory, None, 77, top, RED);
            score_text(memory, None, 94, bottom, YELLOW);
        }
        return 0;
    }
    if !matches!(game.state,State::Wave|State::Refill|State::Dying|State::Boss|State::BossBlast) {
        if changed { title(memory,game,table,status); }
        if game.state==State::Initials {
            let detail=u32::from_be_bytes([len,initials[0],initials[1],initials[2]]);
            if changed || page.initials!=detail {
                initial_line(memory,initials,len,changed);
                page.initials=detail;
            }
        }
        return 0;
    }

    let ship=Point { x:game.ship_x,y:SHIP_Y };
    let pose=game.ship_pose();
    let ship_tag=(game.ship_x as u16)*16+u16::from(pose);
    let move_ship=changed||page.ship!=ship_tag;
    // A screen change already erased every old object. New histories are
    // written below; avoid resetting them just to clear empty rectangles.
    if !changed {
        if move_ship { page.previous[0].erase(memory); }
        for bounds in &page.previous[1..] {
            bounds.erase(memory);
        }
        for bounds in page.objects.0 {
            bounds.erase(memory);
        }
    }
    let mut copy_left=0;
    if changed || page.energy!=game.energy || page.score!=game.score {
        copy_left=hud(memory,game,changed,page.score);
        page.energy=game.energy;
        page.score=game.score;
    }
    if changed && game.state==State::Refill { summary(memory,game); }
    if move_ship && game.state != State::Dying {
        #[cfg(feature = "sg24")]
        cache.draw_ship(memory,actor_art(7,pose),ship,pose);
        #[cfg(not(feature = "sg24"))]
        cache.draw_ship(memory,ship,pose);
        page.previous[0]=Bounds::sprite(ship, i16::from(SHIP_WIDTH), i16::from(SHIP_HEIGHT));
        page.ship=ship_tag;
    }
    page.objects = Regions::default();
    #[cfg(not(feature = "sg24"))]
    if let Some(boss) = game.boss() {
        page.objects.include(Bounds::sprite(boss.origin, i16::from(BOSS_WIDTH), i16::from(BOSS_HEIGHT)));
        if boss.health == 0 {
            blit::boss(memory, effects::frame(crate::game::EffectKind::Blast, boss.pose), boss.origin, true);
        } else {
            blit::boss(memory, kaiju_art(boss.pose), boss.origin, false);
        }
    }
    let mut batch=blit::Batch::new(memory);
    for enemy in game.enemies() {
        let bounds = Bounds::sprite(enemy.origin, i16::from(enemy.size), i16::from(enemy.height));
        batch.push(enemy_art(enemy),enemy.origin,enemy.size,enemy.height/ROW_REPEAT,page.objects.include(bounds));
    }
    for effect in game.effects() {
        let bounds = Bounds::sprite(effect.origin, 8, i16::from(8 * ROW_REPEAT));
        batch.push(effects::frame(effect.kind,effect.phase()),effect.origin,8,8,
                      page.objects.include(bounds));
    }
    if game.state == State::Dying {
        let phase = game.death_phase();
        let center = (ship.x + i16::from(SHIP_WIDTH) / 2) & !3;
        let y = SHIP_Y + i16::from((SHIP_HEIGHT - 8 * ROW_REPEAT) / 2);
        for x in [center - 4 - i16::from(phase) * 4, center + i16::from(phase) * 4] {
            let at = Point { x: x.clamp(0, 120), y };
            let bounds = Bounds::sprite(at, 8, i16::from(8 * ROW_REPEAT));
            batch.push(effects::frame(crate::game::EffectKind::Blast,phase),
                       at,8,8,page.objects.include(bounds));
        }
    }
    batch.flush();
    drop(batch);
    let shot_ink = if screen::PRIMARY_PMODE3 { YELLOW } else { RED };
    let mut shots = Bounds::default();
    for shot in game.shots {
        if let Some(at) = shot {
            draw_shot(memory, at, 4, shot_ink.value());
            shots.include(Bounds::sprite(at, 1, 4));
        }
    }
    page.previous[1] = shots;
    page.previous[2] = if let Some(at) = game.enemy_shot {
        draw_shot(memory, at, ENEMY_SHOT_HEIGHT, shot_ink.value());
        Bounds::sprite(at, 1, ENEMY_SHOT_HEIGHT)
    } else { Bounds::default() };
    page.previous[3] = if game.shielding {
        let at = Point { x: ship.x, y: SHIP_Y - SHIELD_HEIGHT };
        draw_shield(memory, at);
        Bounds::sprite(at, i16::from(SHIP_WIDTH), SHIELD_HEIGHT)
    } else { Bounds::default() };
    copy_left
}

// Read-only telemetry for the emulator harness, outside both framebuffers.
fn trace(index:usize, byte:u8) {
    unsafe { core::ptr::write_volatile((0x4c00+index) as *mut u8,byte); }
}

#[unsafe(no_mangle)]
#[inline(never)]
pub extern "C" fn orbital_presented() { trace(31,1); }

#[unsafe(no_mangle)]
#[inline(never)]
pub extern "C" fn orbital_drawing() { trace(31,2); }
#[cfg(feature="blitter-ab")]
#[unsafe(no_mangle)]
#[inline(never)]
pub extern "C" fn orbital_blits_finished(){trace(31,3);}


#[unsafe(no_mangle)]
#[inline(never)]
pub extern "C" fn orbital_saving() { trace(31,3); }

unsafe extern "C" {
    fn orbital_title_reset_arm();
    fn orbital_title_reset_disarm();
}

pub fn run() -> Result<(),()> {
    let mut firmware = unsafe { Firmware::claim() }.map_err(|_| ())?;
    // PCLEAR 8 reserves both complete pages; the BASIC loader places its
    // stack above them, and the linker starts this executable above $4d00.
    let [front,back] = [0x0e00,0x2600].map(|address| {
        unsafe { core::slice::from_raw_parts_mut(address as *mut u8,6144) }
    });
    let from_save = mailbox::command() == mailbox::OVER;
    // Both sequencers publish this marker only on a successful cover exit.
    let from_cover = unsafe {
        core::ptr::read_volatile(0x4c60 as *const u8) == 0xa5 ||
        core::ptr::read_volatile(0x4c50 as *const u8) == 0xa5
    };
    let mut pages = [Page::default();2];
    let mut cache = Cache::new();
    let mut sound = Sound::new();
    let mut music = MenuMusic::new();
    let mut game = Game::new();
    let mut table = mailbox::table();
    if from_save {
        game.state = State::Over;
        game.score = mailbox::final_score();
        game.energy = 0;
    }
    let status = mailbox::status();
    let (front, back) = if from_cover {
        draw(back, &mut pages[0], &mut cache, &game, table, *b"___", 0, status);
        (back, front)
    } else {
        if !from_save { front.fill(screen::BACKGROUND); }
        back.fill(screen::BACKGROUND);
        (front, back)
    };
    let mut video = critical::with(|_| unsafe {
        while from_cover && !hardware::wait_for_vsync() {}
        DoubleBuffer::claim(screen::MODE, front, back, VideoState::BASIC,
                            Machine::Coco12, screen::CONFIG)
    }).map_err(|_| ())?;
    mailbox::set_command(0);
    if game.state == State::Title {
        // The banked entry owns the original BASIC stack and keeps it live
        // while this title borrows the reset vectors.
        unsafe { orbital_title_reset_arm(); }
    }
    let mut initials = *b"___";
    let mut len = 0;
    let mut before = Keys::scan();
    let mut tick = 0u16;
    loop {
        let page = video.back_index();
        let mut keys = Keys::scan();
        if matches!(game.state, State::Title | State::Over)
            && pages[page].screen == game.state as u8 + 1
        {
            let mut dac = firmware.audio();
            music.prepare();
            loop {
                if keys.pressed(before, 1, 2) || keys.start_pressed(before)
                    || keys.break_pressed(before)
                { break; }
                before = keys;
                music.tick(&mut dac);
                trace(30, 16);
                orbital_drawing();
                orbital_presented();
                keys = Keys::scan();
            }
        }
        let enter = keys.pressed(before,0,6);
        let quit = keys.pressed(before,1,2);
        if keys.break_pressed(before) {
            if game.state == State::Initials { game.state = State::Over; } else { break; }
        }
        match game.state {
            State::Title | State::Over => {
                if quit { break; }
                if keys.start_pressed(before) {
                    unsafe { orbital_title_reset_disarm(); }
                    game.start();
                }
            }
            State::Initials => {
                if keys.pressed(before,5,3) && len > 0 {
                    len -= 1;
                } else if let Some(letter) = keys.letter(before) {
                    if len < 3 { initials[usize::from(len)] = letter; len += 1; }
                } else if enter && len == 3 {
                    table.insert(Score { initials, points: game.score });
                    mailbox::set_table(table);
                    mailbox::set_final_score(game.score);
                    mailbox::set_command(mailbox::SAVE);
                    game.state = State::Over;
                    let page = video.back_index();
                    draw(video.memory_mut().map_err(|_| ())?,&mut pages[page],
                         &mut cache,&game,table,initials,len,SAVING);
                    while video.present().is_err() {}
                    // The disk loader can use the second page. Park the
                    // saving screen in the first page before returning.
                    let (front, back) = video.pages().map_err(|_| ())?;
                    if front.as_ptr() as u16 != 0x0e00 {
                        blit::copy_rows(front,back,0,192);
                        while video.present().is_err() {}
                    }
                    orbital_saving();
                    // The loader reserves this page until the game resumes.
                    unsafe { video.leave_displayed(); }
                    return Ok(());
                }
            }
            State::Wave | State::Refill | State::Dying | State::Warning | State::Boss | State::BossBlast | State::Victory => {
                if quit { break; }
                game.step(keys.controls(), first_opaque);
                if game.state == State::Over && table.rank(game.score).is_some() {
                    game.state = State::Initials;
                    initials = *b"___";
                    len = 0;
                }
            }
        }
        before = keys;
        trace(0,game.state as u8);
        trace(1,game.energy);
        trace(2,game.wave);
        trace(3,game.ship_x as u8);
        trace(4,game.hits as u8);
        trace(5,game.resolved as u8);
        trace(6,page as u8);
        let [left_shot, right_shot] = game.shots;
        trace(7,u8::from(left_shot.is_some()) + u8::from(right_shot.is_some()));
        let first = game.boss().or_else(|| game.enemies().next());
        trace(8,first.map_or(255, |enemy| (enemy.origin.x+i16::from(enemy.size/2)) as u8));
        trace(9,first.map_or(255, |enemy| (enemy.origin.y+i16::from(enemy.height/2)) as u8));
        trace(10,len);
        trace(11,status);
        for (i,value) in game.score.to_be_bytes().into_iter().enumerate() { trace(12+i,value); }
        trace(16,(tick>>8) as u8);
        trace(17,tick as u8);
        let energy_address = (&game.energy as *const u8 as u16).to_be_bytes();
        trace(18,energy_address[0]);
        trace(19,energy_address[1]);
        trace(20,game.ticks);
        trace(21,first.map_or(255,|enemy| enemy.kind));
        trace(22,first.map_or(255,|enemy| enemy.pose));
        trace(23,game.ship_pose());
        trace(24,game.active_slots());
        trace(25,game.pitch.unwrap_or(255));
        trace(26,first.map_or(0,|enemy| enemy.health));
        let total = game.total().to_be_bytes();
        trace(27,total[0]);
        trace(28,total[1]);
        trace(29,game.sound);
        let played = if matches!(game.state, State::Wave | State::Refill | State::Victory) || game.sound != 0 {
            sound.tick(&mut firmware, &game)
        } else { 0 };
        trace(30,played);
        trace(32,game.active().to_be_bytes()[0]);
        trace(33,game.active().to_be_bytes()[1]);
        let effect=game.effects().next();
        trace(34,effect.map_or(255,|e| e.kind as u8));
        trace(35,effect.map_or(255,|e| e.phase()));
        trace(36,initials[0]);
        trace(37,initials[1]);
        trace(38,initials[2]);
        for (i, value) in [(&game.wave as *const u8 as u16).to_be_bytes(),
                           (&game.screen_limit as *const u8 as u16).to_be_bytes()]
            .into_iter().flatten().enumerate()
        {
            trace(39 + i, value);
        }
        trace(43, right_shot.map_or(255, |shot| shot.x as u8));
        trace(44, left_shot.map_or(255, |shot| shot.x as u8));
        trace(45, game.enemy_shot.map_or(255, |shot| shot.x as u8));
        trace(46, game.lap_display());
        trace(47, game.medals().min(255) as u8);
        let [hi,lo] = (&game.lap as *const u16 as u16).to_be_bytes();
        trace(48, hi);
        trace(49, lo);
        game.sound=0;
        orbital_drawing();
        let menu=matches!(game.state,State::Title|State::Initials|State::Over);
        let copy_menu=menu && pages[page^1].screen!=game.state as u8+1;
        let copy_score=!menu && pages[page^1].screen==game.state as u8+1
            && pages[page^1].score!=game.score;
        let prior_score=pages[page].score;
        let score_left=draw(video.memory_mut().map_err(|_| ())?,&mut pages[page],&mut cache,&game,table,initials,len,status);
        #[cfg(feature="blitter-ab")]
        orbital_blits_finished();
        // If rendering did not cross a field edge, wait for one before
        // present() waits for the next. This caps fast frames at 30 Hz on NTSC.
        if unsafe { core::ptr::read_volatile(0xff03 as *const u8) } & 0x80 == 0 {
            critical::with(|_| unsafe { hardware::wait_for_vsync() });
        }
        while video.present().is_err() {}
        if copy_menu {
            let (front,back)=video.pages().map_err(|_| ())?;
            blit::copy_rows(front,back,0,192);
            pages[page^1]=pages[page];
        } else if game.state==State::Initials && pages[page^1].initials!=pages[page].initials {
            let (front,back)=video.pages().map_err(|_| ())?;
            blit::copy_rows(front,back,133,11);
            pages[page^1].initials=pages[page].initials;
        } else if copy_score {
            let (front,back)=video.pages().map_err(|_| ())?;
            if !screen::SG && pages[page^1].score==prior_score {
                blit::copy_rect(front,back,score_left,19,HUD_Y as u8+2,7);
            } else {
                blit::copy_rows(front,back,HUD_Y as u8,10);
            }
            pages[page^1].score=game.score;
        }
        orbital_presented();
        tick = tick.wrapping_add(1);
    }
    video.close().map_err(|_| ())
}
