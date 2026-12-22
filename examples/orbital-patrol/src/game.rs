//! Pure rules. The frontend supplies input snapshots and an opacity query.
use crate::formations::{Layout, SLOTS};

include!("../generated/offsets.rs");
const ROUTES: &[u8] = include_bytes!("../generated/routes.bin");
pub const POINTS: [u16; 7] = [100, 150, 200, 250, 300, 350, 400];
pub const ARMOR: [u8; 7] = [2, 3, 4, 3, 1, 2, 5];
pub const SHIP_Y: i16 = 136;
pub const HUD_Y: i16 = 168;
pub const SHOT_SOUND: u8 = 1;
pub const HIT_SOUND: u8 = 2;
pub const ESCAPE_SOUND: u8 = 4;
const PERFECT: u16 = 500;
const SHOT_SPEED: i16 = 20;
const EFFECT_TICKS: u8 = 8;

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct Point { pub x: i16, pub y: i16 }

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum State { Title, Wave, Refill, Initials, Over }

#[derive(Clone, Copy)]
pub struct Enemy {
    pub origin: Point,
    pub kind: u8,
    pub pose: u8,
    pub health: u8,
    pub size: u8,
    pub members: u16,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum EffectKind { Blast, Escape }

#[derive(Clone, Copy)]
pub struct Effect {
    pub kind: EffectKind,
    pub origin: Point,
    ticks: u8,
}
impl Effect {
    pub fn phase(self) -> u8 { (EFFECT_TICKS - self.ticks) >> 1 }
}

#[derive(Clone, Copy)]
struct Slot {
    members: u16,
    kind: u8,
    health: u8,
    effect: Option<Effect>,
}
impl Slot {
    const EMPTY: Self = Self { members: 0, kind: 0, health: 0, effect: None };
}

#[derive(Clone, Copy)]
struct Flight {
    center: Point,
    offset: u16,
    end: u16,
    start: u16,
}
impl Flight {
    const EMPTY: Self = Self { center: Point { x: 0, y: 0 }, offset: 0, end: 0, start: 0 };

    fn new(route: u8) -> Self {
        let i = usize::from(OFFSETS[usize::from(route)]);
        let center = Point { x: i16::from(ROUTES[i]), y: i16::from(ROUTES[i + 1] as i8) };
        let start = (i+2) as u16;
        Self { center, offset: start, end: OFFSETS[usize::from(route)+1], start }
    }

    fn advance(&mut self) -> bool {
        if self.offset == self.end { return false; }
        let delta = ROUTES[usize::from(self.offset)];
        self.center.x += i16::from((delta as i8) >> 4);
        self.center.y += i16::from(((delta << 4) as i8) >> 4);
        self.offset += 1;
        true
    }

    fn pitch(self) -> u8 {
        (((self.offset-self.start)*8/(self.end-self.start)) as u8).min(7)
    }
}

#[derive(Clone, Copy, Default)]
pub struct Input { pub left: bool, pub right: bool, pub fire: bool }

pub struct Game {
    pub state: State,
    pub route: u8,
    pub lap: u16,
    pub score: u32,
    pub energy: u8,
    pub ship_x: i16,
    pub shot: Option<Point>,
    pub resolved: u16,
    pub hits: u16,
    pub bonus: u16,
    pub recovery: u8,
    pub ticks: u8,
    pub sound: u8,
    pub pitch: Option<u8>,
    flight: Flight,
    layout: Layout,
    slots: [Slot; SLOTS],
    anchor: Point,
    active: u16,
    active_slots: u8,
    delay: u8,
    firing: u8,
    trigger: bool,
    refill_target: u8,
}

impl Game {
    pub const fn new() -> Self {
        Self {
            state: State::Title, route: 0, lap: 1, score: 0, energy: 100,
            ship_x: 56, shot: None, resolved: 0, hits: 0, bonus: 0, recovery: 0, ticks: 0,
            sound: 0, pitch: None, flight: Flight::EMPTY, layout: Layout::EMPTY,
            slots: [Slot::EMPTY; SLOTS], anchor: Point { x: 0, y: 0 },
            active: 0, active_slots: 0, delay: 0, firing: 0, trigger: false, refill_target: 100,
        }
    }

    pub fn start(&mut self) {
        *self = Self::new();
        self.launch();
    }

    pub fn total(&self) -> u16 {
        (self.lap-1).saturating_mul(18).saturating_add(u16::from(self.route)+2)
    }

    pub fn active(&self) -> u16 { self.active }
    pub fn active_slots(&self) -> u8 { self.active_slots }
    pub fn block_height(&self) -> u8 { self.layout.height() }
    pub fn block_top(&self) -> u8 { self.anchor.y as u8 }

    pub fn ship_pose(&self) -> u8 {
        if self.firing > 4 { 2 }
        else if self.shot.is_some() || self.trigger || self.firing != 0 { 2 + ((self.ticks >> 2) & 1) }
        else { (self.ticks >> 2) & 1 }
    }

    pub fn enemies(&self) -> impl Iterator<Item = Enemy> + '_ {
        let mut positions = self.layout.positions(self.anchor);
        let size = self.layout.size();
        let pose = self.ticks >> 3;
        self.slots[..self.layout.slots()].iter().filter_map(move |slot| {
            let origin = positions.next();
            (slot.members != 0).then_some(Enemy {
                origin, size, pose, health: slot.health, kind: slot.kind, members: slot.members,
            })
        })
    }

    pub fn effects(&self) -> impl Iterator<Item = Effect> + '_ {
        self.slots[..self.layout.slots()].iter().filter_map(|slot| slot.effect)
    }

    fn launch(&mut self) {
        self.state = State::Wave;
        self.flight = Flight::new(self.route);
        self.active = self.total();
        self.layout = Layout::new(self.active);
        let count = self.layout.slots() as u16;
        self.active_slots = count as u8;
        let per_slot = self.active / count;
        let extra = self.active % count;
        let first = (self.total()-2) % 7;
        for (i, slot) in self.slots[..usize::from(count)].iter_mut().enumerate() {
            let kind = ((first + i as u16) % 7) as u8;
            *slot = Slot { kind, members: per_slot + u16::from((i as u16) < extra),
                           health: ARMOR[usize::from(kind)], effect: None };
        }
        self.anchor = self.layout.anchor(self.flight.center);
        self.pitch = Some(0);
    }

    fn add(&mut self, points: u16) {
        self.score = (self.score + u32::from(points)).min(999_999);
    }

    fn hit(&mut self, index: usize, origin: Point) {
        self.shot = None;
        let slot = &mut self.slots[index];
        slot.health -= 1;
        if slot.health != 0 { return; }
        slot.members -= 1;
        slot.effect = Some(Self::effect(EffectKind::Blast, origin, self.layout.size()));
        self.active -= 1;
        self.active_slots -= u8::from(slot.members == 0);
        self.hits += 1;
        self.resolved += 1;
        let kind = slot.kind;
        slot.health = ARMOR[usize::from(kind)];
        self.add(POINTS[usize::from(kind)]);
        self.sound |= HIT_SOUND;
    }

    fn effect(kind: EffectKind, origin: Point, size: u8) -> Effect {
        let margin = i16::from(size-8);
        let origin = Point { x: origin.x + ((margin/2) & !3), y: origin.y + margin };
        Effect { kind, origin, ticks:EFFECT_TICKS }
    }

    fn escape(&mut self) {
        let mut positions = self.layout.positions(self.anchor);
        let size = self.layout.size();
        for slot in &mut self.slots[..self.layout.slots()] {
            let origin = positions.next();
            if slot.members != 0 {
                slot.effect = Some(Self::effect(EffectKind::Escape, origin, size));
                slot.members = 0;
            }
        }
        self.resolved += self.active;
        self.energy = self.energy.saturating_sub((self.active.min(20)*5) as u8);
        self.active = 0;
        self.active_slots = 0;
        self.sound |= ESCAPE_SOUND;
    }

    fn finish_wave(&mut self) {
        if self.energy == 0 {
            self.state = State::Over;
            return;
        }
        self.state = State::Refill;
        self.shot = None;
        self.trigger = false;
        self.firing = 0;
        self.bonus = if self.hits == self.total() { PERFECT } else { 0 };
        self.add(self.bonus);
        self.refill_target = (self.energy + (self.hits.min(13) as u8*8).min(100)).min(100);
        self.recovery = self.refill_target-self.energy;
        self.delay = 28;
    }

    #[inline(never)]
    fn step_shot(&mut self, previous: Point, mut opaque: impl FnMut(Enemy, Point) -> bool) {
        let next = Point { x: previous.x, y: previous.y-SHOT_SPEED };
        self.shot = (next.y >= 0).then_some(next);
        let size = self.layout.size();
        let mut positions = self.layout.positions(self.anchor);
        // Visit candidates in the shot's direction of travel, starting
        // at the bottom of the formation.
        let mut target = None;
        for (index, slot) in self.slots[..self.layout.slots()].iter().enumerate() {
            let origin = positions.next();
            if slot.members == 0 || (next.x-origin.x) as u16 >= u16::from(size) { continue; }
            let bottom = previous.y.min(origin.y+2*i16::from(size)-1);
            let start = next.y.max(origin.y).max(0);
            if start > bottom || target.is_some_and(|(_,_,old_y)| old_y >= bottom) { continue; }
            let enemy = Enemy { origin, size, kind:slot.kind, pose:self.ticks >> 3,
                                members:slot.members, health:slot.health };
            if let Some(y) = (start..=bottom).rev().find(|y| opaque(enemy, Point { x:next.x, y:*y })) {
                if target.is_none_or(|(_,_,old_y)| y > old_y) { target = Some((index, origin, y)); }
            }
        }
        if let Some((index, origin, _)) = target { self.hit(index, origin); }
    }

    pub fn step(&mut self, input: Input, opaque: impl FnMut(Enemy, Point) -> bool) {
        self.sound = 0;
        self.pitch = None;
        self.ticks = self.ticks.wrapping_add(1);
        self.firing = self.firing.saturating_sub(1);
        self.trigger = self.state==State::Wave && self.energy!=0 && input.fire;
        let direction = i16::from(input.right)-i16::from(input.left);
        self.ship_x = (self.ship_x+direction).clamp(0,112);
        if self.state == State::Refill {
            self.energy = (self.energy+4).min(self.refill_target);
            self.delay -= 1;
            if self.delay == 0 {
                self.route += 1;
                if self.route == 18 {
                    self.route = 0;
                    self.lap = self.lap.saturating_add(1);
                }
                self.resolved = 0;
                self.hits = 0;
                self.launch();
            }
            return;
        }
        if self.state != State::Wave { return; }
        let mut effects = false;
        for slot in &mut self.slots[..self.layout.slots()] {
            if let Some(effect) = &mut slot.effect {
                effect.ticks -= 1;
                if effect.ticks == 0 { slot.effect = None; } else { effects = true; }
            }
        }
        if self.active == 0 && !effects {
            self.finish_wave();
            return;
        }
        if let Some(previous) = self.shot {
            self.step_shot(previous, opaque);
        } else if input.fire && self.energy != 0 {
            self.shot = Some(Point { x: self.ship_x+8, y: SHIP_Y-4 });
            self.firing = 8;
            self.sound |= SHOT_SOUND;
        }
        if self.active != 0 {
            self.pitch = Some(self.flight.pitch());
            if self.flight.advance() {
                self.anchor = self.layout.anchor(self.flight.center);
            } else {
                self.escape();
                self.pitch = None;
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn every_wave_enters_in_a_single_update_and_stays_on_screen() {
        for (lap, route) in [(1,0),(1,7),(2,0),(10,17)] {
            let mut game = Game::new();
            game.lap=lap;
            game.route=route;
            game.launch();
            assert_eq!(game.active(),game.total());
            assert_eq!(game.enemies().map(|enemy| enemy.members).sum::<u16>(),game.total());
            let mut pitch=0;
            while game.active()!=0 {
                for enemy in game.enemies() {
                    assert!(enemy.origin.x>=0 && enemy.origin.x+i16::from(enemy.size)<=128);
                    assert!(enemy.origin.y>=0 && enemy.origin.y+2*i16::from(enemy.size)<=SHIP_Y);
                }
                let next=game.flight.pitch();
                assert!(next>=pitch);
                pitch=next;
                game.step(Input::default(),|_,_|false);
            }
            assert_eq!(game.resolved,game.total());
            assert_eq!(pitch,7);
        }
    }

    #[test]
    fn blast_and_escape_have_separate_phases_and_do_not_stop_movement() {
        let mut game=Game::new();
        game.start();
        let origin=game.enemies().next().unwrap().origin;
        game.slots[0].health=1;
        game.hit(0,origin);
        assert_eq!(game.score,100);
        assert_eq!(game.energy,100);
        assert_eq!(game.effects().next().unwrap().kind,EffectKind::Blast);
        let x=game.ship_x;
        for _ in 0..4 { game.step(Input{right:true,..Input::default()},|_,_|false); }
        assert_eq!(game.ship_x,x+4);
        assert_eq!(game.effects().next().unwrap().phase(),2);
        game.escape();
        assert_eq!(game.energy,95);
        assert_eq!(game.effects().last().unwrap().kind,EffectKind::Escape);
    }

    #[test]
    fn destroys_award_points_only_after_armor_is_gone() {
        let mut game=Game::new();
        game.start();
        let origin=game.enemies().next().unwrap().origin;
        assert_eq!(game.enemies().next().unwrap().health,2);
        game.hit(0,origin);
        assert_eq!(game.score,0);
        assert_eq!(game.enemies().next().unwrap().health,1);
        game.hit(0,origin);
        assert_eq!(game.score,100);
        assert_eq!(game.energy,100);
        assert_eq!(ARMOR[4],1);
        assert_eq!(ARMOR[6],5);
    }

    #[test]
    fn wave_wrap_adds_enemies_and_lets_player_move_during_refill() {
        let mut game=Game::new();
        game.start();
        game.route=17;game.energy=5;game.hits=19;game.resolved=19;game.active=0;
        game.finish_wave();
        let x=game.ship_x;
        for _ in 0..28 { game.step(Input{right:true,..Input::default()},|_,_|false); }
        assert_eq!(game.ship_x,x+28);
        assert_eq!((game.state,game.route,game.lap,game.total(),game.active()),(State::Wave,0,2,20,20));
        assert_eq!((game.energy,game.score),(100,500));
    }

    #[test]
    fn keeps_firing_pose_while_the_trigger_is_held_and_returns_to_idle() {
        let mut game=Game::new();
        game.start();
        let input=Input { fire:true,..Input::default() };
        for _ in 0..24 {
            game.step(input,|_,_|false);
            assert!(game.ship_pose()>=2);
        }
        for _ in 0..10 { game.step(Input::default(),|_,_|false); }
        assert!(game.ship_pose()<2);
    }
}
