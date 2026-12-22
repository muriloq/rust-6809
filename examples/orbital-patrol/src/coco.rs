//! Connects the game rules to the CoCo's keyboard, graphics and video crates.
use coco_graphics::{
    Index2, Pmode3,
    font::{Font, FONT_4X8}, sprite::Frame,
};
use coco_runtime::{basic::Firmware, critical, hardware};
use coco_video::{DisplayConfig, VideoMemory, hdb::{DoubleBuffer, Machine, VideoState}};
use crate::{
    audio::Sound,
    blit::{self,Cache},
    effects, lettering,
    game::{Enemy, Game, Input, Point, State, HUD_Y, SHIP_Y},
    scores::{Score, Table, mailbox},
};

const GREEN: Index2 = Index2::new(0).unwrap();
const YELLOW: Index2 = Index2::new(1).unwrap();
const BLUE: Index2 = Index2::new(2).unwrap();
const RED: Index2 = Index2::new(3).unwrap();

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

const fn downsample<const N:usize>(image:&[u8], width:usize, size:usize) -> [u8;N] {
    let scale=width/size;
    let mut result=[0;N];
    let mut y=0;
    while y<size {
        let mut x=0;
        while x<size {
            let mut votes=[0u8;4];
            let mut dy=0;
            while dy<scale {
                let mut dx=0;
                while dx<scale {
                    let sx=x*scale+dx;
                    let sy=y*scale+dy;
                    let code=(image[sy*(width/4)+sx/4]>>(6-2*(sx&3)))&3;
                    if code!=0 { votes[code as usize]+=1; }
                    dx+=1;
                }
                dy+=1;
            }
            let mut color=0;
            let mut code=1;
            while code<4 {
                if votes[code]>votes[color] { color=code; }
                code+=1;
            }
            result[y*(size/4)+x/4]|=(color as u8)<<(6-2*(x&3));
            x+=1;
        }
        y+=1;
    }
    result
}

const fn compact_art() -> [[[u8;16];4];7] {
    let mut result=[[[0;16];4];7];
    let mut kind=0;
    while kind<7 {
        let mut pose=0;
        while pose<4 {
            result[kind][pose]=downsample(ART[kind][pose],if kind==6 {32}else{16},8);
            pose+=1;
        }
        kind+=1;
    }
    result
}
static SMALL: [[[u8;16];4];7] = compact_art();
static DRAGON: [[u8;64];4] = [
    downsample(ART[6][0],32,16), downsample(ART[6][1],32,16),
    downsample(ART[6][2],32,16), downsample(ART[6][3],32,16),
];

fn enemy_art(enemy:Enemy) -> &'static [u8] {
    let pose=usize::from(enemy.pose&3);
    if enemy.size==8 { &SMALL[usize::from(enemy.kind)][pose] }
    else if enemy.kind==6 { &DRAGON[pose] }
    else { ART[usize::from(enemy.kind)][pose] }
}

fn opaque(enemy: Enemy, point: Point) -> bool {
    let x=(point.x-enemy.origin.x) as u8;
    let y=(point.y-enemy.origin.y) as u8;
    if x>=enemy.size || y>=2*enemy.size { return false; }
    let art=enemy_art(enemy);
    let byte=art[usize::from(y/2)*usize::from(enemy.size/4)+usize::from(x/4)];
    byte & (0xc0 >> (2*(x&3))) != 0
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
    previous: [Bounds;3],
    initials: u32,
    screen: u8,
    energy: u8,
    score: u32,
    ship: u16,
}

fn decimal(mut number: u32, out: &mut [u8]) {
    for byte in out.iter_mut().rev() {
        *byte = b'0' + (number%10) as u8;
        number /= 10;
    }
}

fn text(memory:&mut[u8],x:Option<u8>,y:u8,value:&[u8],color:Index2) {
    lettering::paint(memory,value,x,y,color.value());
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

fn title(memory:&mut[u8],game:&Game,table:Table,status:u8) {
    if game.state == State::Title {
        let font=Font::new(&FONT_4X8,32,4,8).unwrap();
        lettering::label(memory,&font,b"ORBITAL PATROL",None,17,YELLOW.value(),2);
        text(memory,None,43,b"Press Start to Begin",BLUE);
    } else {
        text(memory,None,23,b"Game Over",RED);
        let mut score=*b"Score 000000";
        decimal(game.score,&mut score[6..]);
        text(memory,None,40,&score,BLUE);
    }
    text(memory,None,62,b"High Scores",BLUE);
    for (i,entry) in table.0.iter().enumerate() {
        let mut row=*b"1. --- ------";
        row[0]+=i as u8;
        row[3..6].copy_from_slice(&entry.initials);
        if entry.points!=0 { decimal(entry.points,&mut row[7..]); }
        text(memory,Some(25),77+i as u8*9,&row,BLUE);
    }
    if game.state==State::Initials {
        text(memory,None,149,b"Enter to save",BLUE);
    } else if game.state==State::Over {
        text(memory,None,138,b"Press Start to Begin",BLUE);
    }
    if status==mailbox::SESSION_ONLY {
        text(memory,None,162,b"Record in RAM only",RED);
    }
}

fn initial_line(memory:&mut[u8],initials:[u8;3],len:u8) {
    blit::clear(memory,0,32,133,142);
    let mut name=*b"Initials ___";
    name[9..9+usize::from(len)].copy_from_slice(&initials[..usize::from(len)]);
    text(memory,None,134,&name,RED);
}

fn summary(memory:&mut[u8],game:&Game) {
    let mut wave=*b"Lap 00000 Route 00";
    decimal(u32::from(game.lap),&mut wave[4..9]);
    decimal(u32::from(game.route)+1,&mut wave[16..]);
    text(memory,None,49,&wave,BLUE);
    let mut hit=*b"Hits 00000/00000";
    decimal(u32::from(game.hits),&mut hit[5..10]);
    decimal(u32::from(game.total()),&mut hit[11..]);
    text(memory,None,65,&hit,BLUE);
    let mut bonus=*b"Bonus 000";
    decimal(u32::from(game.bonus),&mut bonus[6..]);
    text(memory,None,81,&bonus,BLUE);
    let mut recovery=*b"Energy +000";
    decimal(u32::from(game.recovery),&mut recovery[8..]);
    text(memory,None,97,&recovery,RED);
}

fn hud(memory:&mut[u8],game:&Game,changed:bool,score_changed:bool) {
    if changed || score_changed {
        blit::clear(memory,0,32,HUD_Y as u8,HUD_Y as u8+10);
        let mut row = *b"Score 000000";
        decimal(game.score,&mut row[6..]);
        text(memory,Some(4),HUD_Y as u8+2,&row,BLUE);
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
        blit::clear(memory,0,32,0,192);
        page.previous=[Bounds::default();3];
    }
    page.screen=screen;
    if !matches!(game.state,State::Wave|State::Refill) {
        if changed { title(memory,game,table,status); }
        if game.state==State::Initials {
            let detail=u32::from_be_bytes([len,initials[0],initials[1],initials[2]]);
            if changed || page.initials!=detail {
                initial_line(memory,initials,len);
                page.initials=detail;
            }
        }
        return;
    }

    let ship=Point { x:game.ship_x,y:SHIP_Y };
    let pose=game.ship_pose();
    let ship_tag=(game.ship_x as u16)*4+u16::from(pose);
    let move_ship=changed||page.ship!=ship_tag;
    if move_ship { page.previous[0].erase(memory); }
    page.previous[1].erase(memory);
    page.previous[2].erase(memory);
    if changed || page.energy!=game.energy || page.score!=game.score {
        hud(memory,game,changed,page.score!=game.score);
        page.energy=game.energy;
        page.score=game.score;
    }
    if changed && game.state==State::Refill { summary(memory,game); }
    if move_ship {
        let frame=Frame::new(16,16,ART[7][usize::from(pose)],GREEN).unwrap().with_square_pixels().unwrap();
        cache.draw_ship(memory,&frame,ship,pose);
        page.previous[0]=Bounds::sprite(ship,16,32);
        page.ship=ship_tag;
    }
    let mut top=SHIP_Y as u8;
    let mut bottom=0;
    if game.active()!=0 {
        top=game.block_top();
        bottom=top+game.block_height();
        for enemy in game.enemies() {
            blit::aligned(memory,enemy_art(enemy),enemy.origin,enemy.size);
        }
    }
    for effect in game.effects() {
        top=top.min(effect.origin.y as u8);
        bottom=bottom.max(effect.origin.y as u8+16);
        blit::aligned(memory,effects::frame(effect.kind,effect.phase()),effect.origin,8);
    }
    page.previous[1]=Bounds { left:0,right:32,top,bottom };
    page.previous[2]=if let Some(at)=game.shot {
        draw_shot(memory,at);
        Bounds::sprite(at,1,4)
    } else { Bounds::default() };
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
        let first = game.enemies().next();
        trace(8,first.map_or(255, |enemy| (enemy.origin.x+i16::from(enemy.size/2)) as u8));
        trace(9,first.map_or(255, |enemy| (enemy.origin.y+i16::from(enemy.size)) as u8));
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
        let played = if matches!(game.state,State::Wave|State::Refill) || game.sound!=0 {
            sound.tick(&mut firmware,&game)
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
        game.sound=0;
        orbital_drawing();
        let menu=matches!(game.state,State::Title|State::Initials|State::Over);
        let copy_menu=menu && pages[page^1].screen!=game.state as u8+1;
        let copy_score=!menu && pages[page^1].screen==game.state as u8+1
            && pages[page^1].score!=game.score;
        draw(video.memory_mut().map_err(|_| ())?,&mut pages[page],&mut cache,&game,table,initials,len,status);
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
            blit::copy_rows(front,back,133,9);
            pages[page^1].initials=pages[page].initials;
        } else if copy_score {
            let (front,back)=video.pages().map_err(|_| ())?;
            blit::copy_rows(front,back,HUD_Y as u8,10);
            pages[page^1].score=game.score;
        }
        orbital_presented();
        tick = tick.wrapping_add(1);
    }
    video.close().map_err(|_| ())
}
