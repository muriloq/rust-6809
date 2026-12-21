//! Connects the game rules to the CoCo's keyboard, graphics and video crates.
use coco_graphics::{
    ColorConflictPolicy, Index2, Pmode3, Point as Pixel, Surface,
    font::{Font, FONT_4X8}, sprite::Frame,
};
use coco_runtime::{basic::Firmware, critical, hardware};
use coco_video::{DisplayConfig, VideoMemory, hdb::{DoubleBuffer, Machine, VideoState}};
use crate::{
    audio::Sound,
    blit::{self,Cache},
    game::{Enemy, Game, Input, Point, State, HUD_Y, SHIP_Y},
    scores::{Score, Table, mailbox},
};

const GREEN: Index2 = Index2::new(0).unwrap();
const YELLOW: Index2 = Index2::new(1).unwrap();
const BLUE: Index2 = Index2::new(2).unwrap();
const RED: Index2 = Index2::new(3).unwrap();
const POLICY: ColorConflictPolicy = ColorConflictPolicy::RecolorGroup;

macro_rules! asset {
    ($name:literal) => { include_bytes!(concat!("../../sprites/generated/", $name, ".pmode3")) };
}
const ART: [[&[u8]; 4]; 8] = [
    [asset!("invaders/crab-1"),asset!("invaders/crab-2"),asset!("invaders/crab-3"),asset!("invaders/crab-4")],
    [asset!("invaders/beetle-1"),asset!("invaders/beetle-2"),asset!("invaders/beetle-3"),asset!("invaders/beetle-4")],
    [asset!("invaders/scorpion-1"),asset!("invaders/scorpion-2"),asset!("invaders/scorpion-3"),asset!("invaders/scorpion-4")],
    [asset!("invaders/mantis-1"),asset!("invaders/mantis-2"),asset!("invaders/mantis-3"),asset!("invaders/mantis-4")],
    [asset!("spider-1"),asset!("spider-2"),asset!("spider-3"),asset!("spider-4")],
    [asset!("wasp-1"),asset!("wasp-2"),asset!("wasp-3"),asset!("wasp-4")],
    [asset!("dragon-1"),asset!("dragon-2"),asset!("dragon-3"),asset!("dragon-2")],
    [asset!("invaders/defender-1"),asset!("invaders/defender-2"),asset!("invaders/defender-3"),asset!("invaders/defender-4")],
];

fn frame(kind: u8, pose: u8) -> Frame<'static, Pmode3> {
    let size = if kind == 6 { 32 } else { 16 };
    Frame::new(size,size,ART[usize::from(kind)][usize::from(pose&3)],GREEN)
        .unwrap().with_square_pixels().unwrap()
}

fn opaque(enemy: Enemy, point: Point) -> bool {
    let origin = enemy.origin();
    let size = if enemy.kind == 6 { 32 } else { 16 };
    let x = (point.x-origin.x) as u16;
    let y = (point.y-origin.y) as u16;
    x < size && y < size*2 && frame(enemy.kind,enemy.pose).pixel(x,y).is_some()
}

#[derive(Clone, Copy, Default)]
struct Keys([u8;8]);

impl Keys {
    fn scan(_: &mut Firmware) -> Self {
        let mut keys = Self::default();
        // The borrowed Firmware owns PIA0, and the visitor only copies row bits.
        unsafe { hardware::scan_keyboard(|column,rows| {
            keys.0[usize::from(column)] = rows;
            false
        }); }
        keys
    }

    fn held(self, column: usize, row: u8) -> bool {
        self.0[column] & (1<<row) != 0
    }

    fn pressed(self, before: Self, column: usize, row: u8) -> bool {
        self.held(column,row) && !before.held(column,row)
    }

    fn letter(self, before: Self) -> Option<u8> {
        for letter in 1..=26 {
            if self.pressed(before,usize::from(letter&7),letter>>3) {
                return Some(b'@'+letter);
            }
        }
        None
    }

    fn controls(self) -> Input {
        Input {
            left: self.held(5,3) || self.held(2,3),
            right: self.held(6,3) || self.held(0,3),
            fire: self.held(7,3),
        }
    }
}

#[derive(Clone, Copy, Default)]
struct Bounds {
    left: u8,
    right: u8,
    top: u8,
    bottom: u8,
}

impl Bounds {
    fn sprite(at: Point, width: i16, height: i16) -> Self {
        Self {
            left: (at.x.clamp(0,128)/4) as u8,
            right: ((at.x+width+3).clamp(0,128)/4) as u8,
            top: at.y.clamp(0,192) as u8,
            bottom: (at.y+height).clamp(0,192) as u8,
        }
    }

    fn erase(self, memory: &mut [u8]) {
        blit::clear(memory,self.left,self.right,self.top,self.bottom);
    }
}

#[derive(Clone, Copy, Default)]
struct Page {
    previous: [Bounds;6],
    screen: u8,
    energy: u8,
    score: u32,
    detail: u32,
    ship: u16,
}

fn ascii(bytes: &[u8]) -> &str {
    // Callers use fixed ASCII strings, validated initials and decimal digits.
    unsafe { core::str::from_utf8_unchecked(bytes) }
}

fn decimal(mut number: u32, out: &mut [u8]) {
    for byte in out.iter_mut().rev() {
        *byte = b'0' + (number%10) as u8;
        number /= 10;
    }
}

fn text(surface: &mut Surface<'_,Pmode3>, x:i16,y:i16,value:&[u8],color:Index2) {
    let font = Font::console_standard();
    let _ = surface.native_canvas(POLICY).text(Pixel{x,y},ascii(value),&font,color,None,None);
}

/// These HUD and projectile rectangles are already clipped. Work in packed
/// groups and preserve the neighbouring pixels in the first and last byte.
#[inline(never)]
fn rect(memory: &mut [u8], x:u8,y:u8,width:u8,height:u8,color:Index2) {
    let end = x + width - 1;
    let left = usize::from(x >> 2);
    let right = usize::from(end >> 2);
    let ink = color.value()*0x55;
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

fn title(surface:&mut Surface<'_,Pmode3>,game:&Game,table:Table,initials:[u8;3],len:u8,status:u8) {
    match game.state {
        State::Title => {
            let font = Font::new(&FONT_4X8,32,4,8).unwrap();
            let _ = surface.native_canvas(POLICY).text(
                Pixel{x:8,y:17},"ORBITAL PATROL",&font,YELLOW,None,Some(2),
            );
            text(surface,14,43,b"Press Start to Begin",BLUE);
        }
        _ => {
            text(surface,43,23,b"Game Over",RED);
            let mut score = *b"Score 000000";
            decimal(game.score,&mut score[6..]);
            text(surface,34,40,&score,BLUE);
        }
    }
    text(surface,35,62,b"High Scores",BLUE);
    for (i,entry) in table.0.iter().enumerate() {
        let mut row = *b"1. --- ------";
        row[0] += i as u8;
        row[3..6].copy_from_slice(&entry.initials);
        if entry.points != 0 { decimal(entry.points,&mut row[7..]); }
        text(surface,31,77+i as i16*9,&row,BLUE);
    }
    if game.state == State::Initials {
        let mut name = *b"Initials ___";
        name[9..9+usize::from(len)].copy_from_slice(&initials[..usize::from(len)]);
        text(surface,33,134,&name,RED);
        text(surface,16,149,b"Enter to save",BLUE);
    } else if game.state == State::Over {
        text(surface,14,138,b"Press Start to Begin",BLUE);
    }
    if status == mailbox::SESSION_ONLY {
        text(surface,13,162,b"Record in RAM only",RED);
    }
}

fn summary(surface:&mut Surface<'_,Pmode3>,game:&Game) {
    let mut wave = *b"Lap 00000 Route 00";
    decimal(u32::from(game.lap),&mut wave[4..9]);
    decimal(u32::from(game.route)+1,&mut wave[16..]);
    text(surface,17,49,&wave,BLUE);
    let mut hit = *b"Hits 00000/00000";
    decimal(u32::from(game.hits),&mut hit[5..10]);
    decimal(u32::from(game.total()),&mut hit[11..]);
    text(surface,24,65,&hit,BLUE);
    let mut bonus = *b"Bonus 000";
    decimal(u32::from(game.bonus),&mut bonus[6..]);
    text(surface,36,81,&bonus,BLUE);
    let mut recovery = *b"Energy +000";
    decimal(u32::from(game.recovery),&mut recovery[8..]);
    text(surface,32,97,&recovery,RED);
}

fn hud(memory:&mut[u8],game:&Game,changed:bool,score_changed:bool) {
    if changed || score_changed {
        blit::clear(memory,0,32,HUD_Y as u8,HUD_Y as u8+10);
        let mut row = *b"Score 000000";
        decimal(game.score,&mut row[6..]);
        let mut surface = Surface::<Pmode3>::from_bytes(memory).unwrap();
        text(&mut surface,4,HUD_Y+2,&row,BLUE);
    }
    if changed { rect(memory,12,HUD_Y as u8+13,104,7,BLUE); }
    rect(memory,14,HUD_Y as u8+14,100,5,GREEN);
    let color = if game.state==State::Refill && game.recovery!=0 { YELLOW } else { RED };
    if game.energy != 0 {
        rect(memory,14,HUD_Y as u8+14,game.energy,5,color);
    }
}

#[inline(never)]
fn draw_shot(memory:&mut[u8],at:Point) {
    let bit = (at.x as u8)&3;
    let ink = [128,32,8,2][usize::from(bit)];
    let offset = at.y as usize*32+at.x as usize/4;
    // The game accepts only nonnegative playfield coordinates and keeps
    // the whole four-row bolt above the ship.
    let page = memory.as_mut_ptr();
    unsafe {
        for dy in [0,32,64,96] {
            let pixel = page.add(offset+dy);
            *pixel = (*pixel&!(ink|(ink>>1)))|ink;
        }
    }
}

fn draw(memory:&mut[u8],page:&mut Page,cache:&mut Cache,game:&Game,table:Table,initials:[u8;3],len:u8,status:u8) {
    let screen = game.state as u8 + 1;
    let changed = page.screen != screen;
    if changed {
        memory.fill(0);
        page.previous = [Bounds::default();6];
    }
    page.screen = screen;
    let mut surface = Surface::<Pmode3>::from_bytes(memory).unwrap();
    if !matches!(game.state,State::Wave|State::Refill) {
        let detail = u32::from_be_bytes([len,initials[0],initials[1],initials[2]]);
        if changed || page.detail != detail {
            if !changed { surface.clear(GREEN); }
            page.detail = detail;
            title(&mut surface,game,table,initials,len,status);
        }
        return;
    }

    let ship = Point{x:game.ship_x,y:SHIP_Y};
    let pose=game.ship_pose();
    let ship_tag=(game.ship_x as u16)*4+u16::from(pose);
    let move_ship=changed||page.ship!=ship_tag;
    if move_ship { page.previous[0].erase(memory); }
    for bounds in &mut page.previous[1..] {
        bounds.erase(memory);
        *bounds=Bounds::default();
    }
    if changed || page.energy != game.energy || page.score != game.score {
        hud(memory,game,changed,page.score!=game.score);
        page.energy = game.energy;
        page.score = game.score;
    }
    let mut surface = Surface::<Pmode3>::from_bytes(memory).unwrap();
    if changed && game.state == State::Refill { summary(&mut surface,game); }
    if move_ship {
        cache.draw(memory,&frame(7,pose),ship,0,pose);
        page.previous[0] = Bounds::sprite(ship,16,32);
        page.ship=ship_tag;
    }
    for (slot, entry) in game.enemies.iter().enumerate() {
        if let Some(enemy) = entry {
            let at = enemy.origin();
            let size = if enemy.kind==6 { 32 } else { 16 };
            let pose=enemy.pose&3;
            cache.draw(memory,&frame(enemy.kind,pose),at,slot+1,enemy.kind*4+pose);
            page.previous[1+slot] = Bounds::sprite(at,size,size*2);
        }
    }
    if let Some(center) = game.blast {
        let center = Point { x: center.x, y: center.y.clamp(7,SHIP_Y-8) };
        let (x,y) = (center.x as u8, center.y as u8);
        rect(memory,x-4,y-1,9,3,RED);
        rect(memory,x-1,y-6,3,13,YELLOW);
        rect(memory,x-2,y-2,5,5,YELLOW);
        page.previous[4] = Bounds::sprite(Point{x:center.x-4,y:center.y-6},9,13);
    }
    if let Some(at) = game.shot {
        draw_shot(memory,at);
        page.previous[5] = Bounds::sprite(at,1,4);
    }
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

pub fn run() -> Result<(),()> {
    let mut firmware = unsafe { Firmware::claim() }.map_err(|_| ())?;
    // PCLEAR 8 reserves both complete pages; the BASIC loader places its
    // stack above them, and the linker starts this executable above $4d00.
    let [front,back] = [0x0e00,0x2600].map(|address| {
        unsafe { core::slice::from_raw_parts_mut(address as *mut u8,6144) }
    });
    front.fill(0);
    back.fill(0);
    let mut video = unsafe {
        DoubleBuffer::claim(coco_graphics::Mode::Pmode3, front, back, VideoState::BASIC,
                            Machine::Coco12, DisplayConfig::default())
    }.map_err(|_| ())?;
    let mut pages = [Page::default();2];
    let mut cache = Cache::new();
    let mut sound = Sound::new();
    let mut game = Game::new();
    let mut table = mailbox::table();
    if mailbox::command() == mailbox::OVER {
        game.state = State::Over;
        game.score = mailbox::final_score();
        game.energy = 0;
    }
    let status = mailbox::status();
    mailbox::set_command(0);
    let mut initials = *b"___";
    let mut len = 0;
    let mut before = Keys::scan(&mut firmware);
    let mut tick = 0u16;
    loop {
        let keys = Keys::scan(&mut firmware);
        let enter = keys.pressed(before,0,6);
        let quit = keys.pressed(before,1,2);
        // Z, Space and Shift form the other three corners of Break's
        // matrix rectangle. The CoCo cannot distinguish a phantom Break.
        let ghost_break = keys.held(2,3) && keys.held(7,3) && keys.held(7,6);
        if keys.pressed(before,2,6) && !ghost_break {
            if game.state == State::Initials { game.state = State::Over; } else { break; }
        }
        match game.state {
            State::Title | State::Over => {
                if quit { break; }
                if enter { game.start(); }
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
                    break;
                }
            }
            State::Wave | State::Refill => {
                if quit { break; }
                game.step(keys.controls(),opaque);
                if game.state == State::Over && table.rank(game.score).is_some() {
                    game.state = State::Initials;
                    initials = *b"___";
                    len = 0;
                }
            }
        }
        before = keys;
        let page = video.back_index();
        trace(0,game.state as u8);
        trace(1,game.energy);
        trace(2,game.route);
        trace(3,game.ship_x as u8);
        trace(4,game.hits as u8);
        trace(5,game.resolved as u8);
        trace(6,page as u8);
        trace(7,u8::from(game.shot.is_some()));
        let mut enemies = game.enemies.iter().flatten();
        let first = enemies.next().copied();
        trace(8,first.map_or(255, |enemy| enemy.center.x as u8));
        trace(9,first.map_or(255, |enemy| enemy.center.y as u8));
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
        trace(24,if first.is_some() { 1 + enemies.count() as u8 } else { 0 });
        trace(25,game.pitch.unwrap_or(255));
        trace(26,first.map_or(0,|enemy| enemy.health));
        let total = game.total().to_be_bytes();
        trace(27,total[0]);
        trace(28,total[1]);
        trace(29,game.sound);
        let played = if matches!(game.state,State::Wave|State::Refill) || game.sound!=0 {
            sound.tick(&mut firmware,&game)
        } else { 0 };
        trace(30,played);
        game.sound=0;
        orbital_drawing();
        draw(video.memory_mut().map_err(|_| ())?,&mut pages[page],&mut cache,&game,table,initials,len,status);
        // If rendering did not cross a field edge, wait for one before
        // present() waits for the next. This caps fast frames at 30 Hz on NTSC.
        if unsafe { core::ptr::read_volatile(0xff03 as *const u8) } & 0x80 == 0 {
            critical::with(|_| unsafe { hardware::wait_for_vsync() });
        }
        while video.present().is_err() {}
        orbital_presented();
        tick = tick.wrapping_add(1);
    }
    video.close().map_err(|_| ())
}
