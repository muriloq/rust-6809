//! Pure rules. The frontend supplies input snapshots and an opacity query.
const ACTIVE_LIMIT: u8 = 2;
const ENEMY_ORDER: [u8; 7] = [4, 5, 0, 1, 3, 2, 6];
// Keep retiring sprites' effects alive while their replacements fly.
const SLOTS: usize = 11; // Also fits the five-enemy comparison in the emulator harness.
const ENTRY_INTERVAL: u8 = 18;
const AUTOFIRE_INTERVAL: u8 = 8;

include!("../generated/offsets.rs");
const ROUTES: &[u8] = include_bytes!("../generated/routes.bin");
pub const POINTS: [u16; 7] = [100, 150, 200, 250, 300, 350, 400];
pub const ARMOR: [u8; 7] = [2, 3, 4, 3, 1, 2, 5];
pub const SHIP_Y: i16 = HUD_Y - if SHIP_HEIGHT > 32 { SHIP_HEIGHT as i16 } else { 32 };
pub const HUD_Y: i16 = 162;
pub const HIT_SOUND: u8 = 2;
pub const ESCAPE_SOUND: u8 = 4;
pub const SHIELD_SOUND: u8 = 32;
pub const DEATH_SOUND: u8 = 64;
pub const SHIELD_HEIGHT: i16 = 8;
const DEATH_TICKS: u8 = 16;
const ESCAPE_DAMAGE: u8 = 10;
const ENERGY_PER_HIT: u8 = 4;
const MAX_RECOVERY: u8 = 24;
pub const SG: bool = cfg!(feature = "sg24");
pub const PLAY_MARGIN: i16 = if cfg!(feature = "pmode4") { 4 } else { 0 };
pub const ROW_REPEAT: u8 = if !SG || cfg!(feature = "sg24-double") { 2 }
    else if cfg!(feature = "sg24-triple") { 3 }
    else if cfg!(feature = "sg24-square") { 4 }
    else { 1 };
pub const SHIP_WIDTH: u8 = if SG { 32 } else { 16 };
pub const SHIP_HEIGHT: u8 = 16 * ROW_REPEAT;
const SHIP_STEP: i16 = if SG { 1 } else { 2 };
const NEUTRAL_SHIP_POSE: u8 = 5;
pub const CANNON_LEFT: i16 = (SHIP_WIDTH as i16 * 3) / 16;
pub const CANNON_RIGHT: i16 = (SHIP_WIDTH as i16 * 12) / 16;
pub const LAP_CYCLE: u16 = if cfg!(feature = "test-medals") { 10 } else { 100 };
const ENEMY_SHOT_DAMAGE: u8 = 12;
const ENEMY_SHOT_SPEED: i16 = 6;
const ENEMY_FIRE_LIMIT: i16 = 96; // Half of the 192-row screen.
pub const ENEMY_SHOT_HEIGHT: i16 = if SG { 4 } else { 2 };

const PERFECT: u16 = 500;
const SHOT_SPEED: i16 = 20;
const EFFECT_TICKS: u8 = 8;
pub const BOSS_KIND: u8 = 8;
pub const BOSS_WIDTH: u8 = 48;
pub const BOSS_HEIGHT: u8 = 96;
const BOSS_LAST_X: u8 = 128 - PLAY_MARGIN as u8 - BOSS_WIDTH;
const BOSS_STEP: u8 = 4;
const BOSS_HEALTH: u8 = 20;
const WARNING_TICKS: u8 = 90;
const VICTORY_TICKS: u8 = 150;

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct Point { pub x: i16, pub y: i16 }

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum State { Title, Wave, Refill, Initials, Over, Dying, Warning, Boss, BossBlast, Victory }

#[derive(Clone, Copy)]
pub struct Enemy {
    pub origin: Point,
    pub kind: u8,
    pub pose: u8,
    pub health: u8,
    pub size: u8,
    pub height: u8,
    pub row_start: u8,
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
    flight: Flight,
    kind: u8,
    health: u8,
    effect: Option<Effect>,
    fired: bool,
}
impl Slot {
    const EMPTY: Self = Self { flight: Flight::EMPTY, kind: 0, health: 0, effect: None, fired: false };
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

    fn origin(self, width: u8, height: u8) -> Point {
        let width = i16::from(width);
        let height = i16::from(height);
        Point {
            x: (self.center.x - width / 2).clamp(PLAY_MARGIN, 128 - PLAY_MARGIN - width) & !3,
            y: (self.center.y + 24 - height / 2).clamp(PLAY_MARGIN, SHIP_Y - height),
        }
    }

    fn pitch(self) -> u8 {
        #[cfg(target_arch = "mc6809")]
        {
            unsafe extern "C" { fn orbital_pitch(packet: *const u8) -> u8; }
            let packet = [(self.offset-self.start) as u8, (self.end-self.start) as u8];
            // Converted routes have at most 255 deltas; checked by the test.
            return unsafe { orbital_pitch(packet.as_ptr()) };
        }
        #[cfg(not(target_arch = "mc6809"))]
        {
        // The result is clamped to three bits. Three quotient decisions
        // replace general division, including the final endpoint (pitch 7).
        let mut remaining = (self.offset - self.start) * 8;
        let mut divisor = (self.end - self.start) * 4;
        let mut pitch = 0;
        for bit in [4, 2, 1] {
            if remaining >= divisor {
                remaining -= divisor;
                pitch |= bit;
            }
            divisor >>= 1;
        }
        pitch
        }
    }
}

#[derive(Clone, Copy, Default)]
pub struct Input { pub left: bool, pub right: bool, pub shield: bool }

pub struct Game {
    pub state: State,
    pub wave: u8,
    pub lap: u16,
    pub score: u32,
    pub energy: u8,
    pub shielding: bool,
    medals: u8,
    shot_delay: u8,
    #[cfg(not(feature = "sg24"))]
    ship_bank: u8,
    pub ship_x: i16,
    pub shots: [Option<Point>; 2],
    pub enemy_shot: Option<Point>,
    aim_x: i16,
    random: u8,
    pub resolved: u16,
    pub hits: u16,
    pub bonus: u16,
    pub recovery: u8,
    pub ticks: u8,
    pub sound: u8,
    pub pitch: Option<u8>,
    slots: [Slot; SLOTS],
    pending: u16,
    active_slots: u8,
    pub screen_limit: u8,
    next_kind: u8,
    entry_delay: u8,
    delay: u8,
    refill_target: u8,
    boss_health: u8,
    boss_x: u8,
    boss_left: bool,
}

impl Game {
    pub const fn new() -> Self {
        Self {
            state: State::Title, wave: 0, lap: 1, score: 0, energy: 100, shielding: false, medals: 0, shot_delay: 0,
            #[cfg(not(feature = "sg24"))]
            ship_bank: NEUTRAL_SHIP_POSE,
            ship_x: 64 - SHIP_WIDTH as i16 / 2, shots: [None; 2], enemy_shot: None, aim_x: 0, random: 0x6d, resolved: 0, hits: 0, bonus: 0, recovery: 0, ticks: 0,
            sound: 0, pitch: None, slots: [Slot::EMPTY; SLOTS],
            pending: 0, active_slots: 0, screen_limit: ACTIVE_LIMIT, next_kind: 0, entry_delay: 0, delay: 0, refill_target: 100,
            boss_health: 0, boss_x: PLAY_MARGIN as u8, boss_left: false,
        }
    }

    pub fn start(&mut self) {
        *self = Self::new();
        self.launch();
    }

    pub fn total(&self) -> u16 {
        (self.lap-1).saturating_mul(18).saturating_add(u16::from(self.wave)+2)
    }

    pub fn active(&self) -> u16 { self.pending + u16::from(self.active_slots) }
    pub fn active_slots(&self) -> u8 { self.active_slots }
    pub fn ship_pose(&self) -> u8 {
        #[cfg(feature = "sg24")]
        { (self.ticks >> 2) & 1 }
        #[cfg(not(feature = "sg24"))]
        { self.ship_bank }
    }

    pub fn lap_display(&self) -> u8 { (self.lap % LAP_CYCLE) as u8 }

    pub fn medals(&self) -> u16 {
        u16::from(self.medals) + if SG { self.lap / LAP_CYCLE } else { 0 }
    }

    pub fn recovered(&self) -> u8 {
        self.recovery - (self.refill_target - self.energy)
    }

    fn enemy(&self, slot: &Slot) -> Enemy {
        let source_size = if slot.kind == 6 { 32 } else { 16 };
        let size = if SG { source_size * 2 } else { source_size };
        // Fit the square dragon above the ship by clipping whole source
        // rows symmetrically. Every visible pixel keeps its selected aspect.
        let rows = source_size.min((SHIP_Y as u8 - PLAY_MARGIN as u8) / ROW_REPEAT);
        let height = rows * ROW_REPEAT;
        let row_start = (source_size - rows) / 2;
        Enemy { origin: slot.flight.origin(size, height), size, height, row_start,
                pose: self.ticks >> 3, kind: slot.kind, health: slot.health }
    }

    pub fn enemies(&self) -> impl Iterator<Item = Enemy> + '_ {
        self.slots.iter().filter(|slot| slot.health != 0).map(|slot| self.enemy(slot))
    }

    pub fn boss(&self) -> Option<Enemy> {
        if SG || !matches!(self.state, State::Boss | State::BossBlast) { return None; }
        let pose = if self.state == State::BossBlast { (EFFECT_TICKS - self.delay) >> 1 }
                   else { self.ticks >> 3 };
        Some(Enemy { origin: Point { x: i16::from(self.boss_x), y: 0 },
                     kind: BOSS_KIND, pose, health: self.boss_health,
                     size: BOSS_WIDTH, height: BOSS_HEIGHT, row_start: 0 })
    }

    pub fn fanfare_step(&self) -> u8 {
        // Original single-voice DAC cue, ending in a held tonic.
        const FANFARE: [u8; 8] = [14, 18, 21, 28, 26, 21, 28, 28];
        if self.state != State::Victory { return 0; }
        FANFARE.get(usize::from((VICTORY_TICKS - self.delay) >> 2)).copied().unwrap_or(0)
    }

    fn boss_due(&self) -> bool {
        // Each completed lap contributes 18 waves, or -2 modulo ten.
        !SG && (u16::from(self.wave) + 11 - 2 * ((self.lap - 1) % 5)) % 10 == 0
    }

    #[inline(never)]
    fn advance_boss(&mut self) {
        if self.boss_health == 0 {
            self.score = (self.score + 4000 * u32::from(self.lap)).min(999_999);
            self.medals = self.medals.saturating_add(1);
            self.energy = 100;
            self.shots = [None; 2];
            self.enemy_shot = None;
            self.shielding = false;
            self.state = State::BossBlast;
            self.delay = EFFECT_TICKS;
            self.sound = DEATH_SOUND;
            return;
        }
        if self.boss_x == PLAY_MARGIN as u8 { self.boss_left = false; }
        if self.boss_x == BOSS_LAST_X { self.boss_left = true; }
        if self.boss_left { self.boss_x -= BOSS_STEP; }
        else { self.boss_x += BOSS_STEP; }
        self.step_enemy_shot();
    }

    pub fn effects(&self) -> impl Iterator<Item = Effect> + '_ {
        self.slots.iter().filter_map(|slot| slot.effect)
    }

    fn launch(&mut self) {
        self.state = State::Wave;
        self.shot_delay = ENTRY_INTERVAL + 1;
        self.pending = self.total();
        self.next_kind = 0;
        self.admit();
    }

    fn admit(&mut self) {
        let Some(slot) = self.slots.iter_mut().find(|slot| slot.health == 0 && slot.effect.is_none())
        else { return; };
        let kind = ENEMY_ORDER[usize::from(self.next_kind)];
        *slot = Slot { kind, flight: Flight::new(self.wave),
                       health: ARMOR[usize::from(kind)], effect: None, fired: false };
        self.next_kind = (self.next_kind + 1) % 7;
        self.pending -= 1;
        self.active_slots += 1;
        self.entry_delay = ENTRY_INTERVAL;
    }

    fn add(&mut self, points: u16) {
        self.score = (self.score + u32::from(points)).min(999_999);
    }

    fn hit(&mut self, index: usize) {
        self.slots[index].health -= 1;
        if self.slots[index].health != 0 { return; }
        let enemy = self.enemy(&self.slots[index]);
        self.slots[index].effect = Some(Self::effect(EffectKind::Blast, enemy));
        self.active_slots -= 1;
        self.hits += 1;
        self.resolved += 1;
        self.add(POINTS[usize::from(enemy.kind)]);
        self.sound |= HIT_SOUND;
    }

    fn effect(kind: EffectKind, enemy: Enemy) -> Effect {
        let origin = Point {
            x: enemy.origin.x + ((i16::from(enemy.size - 8) / 2) & !3),
            y: enemy.origin.y + i16::from(enemy.height - 8 * ROW_REPEAT) / 2,
        };
        Effect { kind, origin, ticks: EFFECT_TICKS }
    }

    fn escape(&mut self, index: usize) {
        let enemy = self.enemy(&self.slots[index]);
        let slot = &mut self.slots[index];
        slot.effect = Some(Self::effect(EffectKind::Escape, enemy));
        slot.health = 0;
        self.active_slots -= 1;
        self.resolved += 1;
        self.energy = self.energy.saturating_sub(ESCAPE_DAMAGE);
        self.sound |= ESCAPE_SOUND;
    }

    fn advance_enemies(&mut self) {
        let mut lead = None;
        for index in 0..SLOTS {
            let slot = &mut self.slots[index];
            if slot.health == 0 { continue; }
            if !slot.flight.advance() {
                self.escape(index);
                if self.energy == 0 { break; }
                continue;
            }
            if lead.is_none_or(|(_, offset)| slot.flight.offset > offset) {
                lead = Some((index, slot.flight.offset));
            }
        }
        self.entry_delay = self.entry_delay.saturating_sub(1);
        if self.energy != 0 && self.pending != 0 && self.entry_delay == 0 {
            if self.active_slots == self.screen_limit {
                // Each entry starts at the same offset and advances once per
                // update. The furthest along the route entered first.
                let (oldest, _) = lead.unwrap();
                self.escape(oldest);
                lead = None;
            }
            if self.energy != 0 { self.admit(); }
        }
        if self.energy == 0 {
            self.explode();
        } else if let Some((index, _)) = lead {
            self.pitch = Some(self.slots[index].flight.pitch());
        }
    }

    fn finish_wave(&mut self) {
        if self.energy == 0 {
            self.explode();
            return;
        }
        self.state = State::Refill;
        self.shielding = false;
        if SG && self.lap == 1 && self.wave == 9 { self.medals = 1; }
        self.shots = [None; 2];
        self.enemy_shot = None;
        self.bonus = if self.hits == self.total() { PERFECT } else { 0 };
        self.add(self.bonus);
        self.refill_target = (self.energy + self.hits.min(u16::from(MAX_RECOVERY / ENERGY_PER_HIT)) as u8 * ENERGY_PER_HIT).min(100);
        self.recovery = self.refill_target-self.energy;
        self.delay = 28;
    }

    fn fire_chance(&self) -> u8 {
        (12u16 + u16::from(self.wave) * 5 + self.lap.min(60) * 3).min(180) as u8
    }

    pub fn death_phase(&self) -> u8 { (DEATH_TICKS - self.delay) >> 2 }

    fn explode(&mut self) {
        self.state = State::Dying;
        self.delay = DEATH_TICKS;
        self.shots = [None; 2];
        self.shielding = false;
        self.pitch = None;
        self.sound |= DEATH_SOUND;
        self.pending = 0;
        self.active_slots = 0;
        self.enemy_shot = None;
        for slot in &mut self.slots { slot.health = 0; }
    }

    #[inline(never)]
    fn step_enemy_shot(&mut self) {
        if let Some(mut bolt) = self.enemy_shot {
            bolt.x += (self.aim_x - bolt.x).clamp(-2, 2);
            bolt.y += ENEMY_SHOT_SPEED;
            let over_ship = ((bolt.x - self.ship_x) as u16) < u16::from(SHIP_WIDTH);
            let bottom = bolt.y + ENEMY_SHOT_HEIGHT - 1;
            if self.shielding && over_ship && bottom >= SHIP_Y - SHIELD_HEIGHT {
                self.enemy_shot = None;
            } else if bottom >= SHIP_Y {
                self.enemy_shot = None;
                if over_ship {
                    let armor = if SG { 0 } else { self.medals.min(ENEMY_SHOT_DAMAGE - 1) };
                    self.energy = self.energy.saturating_sub(ENEMY_SHOT_DAMAGE - armor);
                    self.sound |= HIT_SOUND;
                    if self.energy == 0 { self.explode(); }
                }
            } else {
                self.enemy_shot = Some(bolt);
            }
            if SG || self.state != State::Boss || self.enemy_shot.is_some() { return; }
        }
        if !SG && self.state == State::Boss {
            self.enemy_shot = Some(Point { x: i16::from(self.boss_x) + i16::from(BOSS_WIDTH / 2),
                                           y: i16::from(BOSS_HEIGHT) - 2 });
            self.aim_x = self.ship_x + i16::from(SHIP_WIDTH / 2);
            return;
        }
        if self.ticks & 7 != 0 { return; }
        let old = self.random;
        self.random = (old >> 1) ^ (0xb8 * (old & 1));
        if self.random >= self.fire_chance() { return; }
        for index in 0..SLOTS {
            let slot = &self.slots[index];
            if slot.health == 0 || slot.fired { continue; }
            let enemy = self.enemy(slot);
            let y = enemy.origin.y + i16::from(enemy.height);
            if y >= ENEMY_FIRE_LIMIT { continue; }
            self.slots[index].fired = true;
            self.enemy_shot = Some(Point { x: enemy.origin.x + i16::from(enemy.size / 2), y });
            self.aim_x = self.ship_x + i16::from(SHIP_WIDTH / 2);
            break;
        }
    }

    #[inline(never)]
    fn step_shot(
        &mut self, previous: Point, mut first_opaque: impl FnMut(Enemy, i16, i16, i16) -> Option<i16>,
    ) -> Option<Point> {
        let next = Point { x: previous.x, y: previous.y-SHOT_SPEED };
        if !SG && self.state == State::Boss {
            if let Some(boss) = self.boss().filter(|boss| boss.health != 0) {
                let top = next.y.max(boss.origin.y);
                let bottom = previous.y.min(i16::from(boss.height) - 1);
                if ((next.x - boss.origin.x) as u16) < u16::from(boss.size) && top <= bottom
                    && first_opaque(boss, next.x, top, bottom).is_some()
                {
                    self.boss_health -= 1;
                    self.sound |= HIT_SOUND;
                    return None;
                }
            }
            return (next.y >= PLAY_MARGIN).then_some(next);
        }
        // Take the first opaque pixel in the shot's direction of travel.
        let mut target = None;
        for (index, slot) in self.slots.iter().enumerate() {
            if slot.health == 0 { continue; }
            let enemy = self.enemy(slot);
            let origin = enemy.origin;
            if (next.x - origin.x) as u16 >= u16::from(enemy.size) { continue; }
            let bottom = previous.y.min(origin.y + i16::from(enemy.height) - 1);
            let start = next.y.max(origin.y);
            if start > bottom || target.is_some_and(|(_, old_y)| old_y >= bottom) { continue; }
            if let Some(y) = first_opaque(enemy, next.x, start, bottom)
                .filter(|&y| target.is_none_or(|(_, old_y)| y > old_y))
            {
                target = Some((index, y));
            }
        }
        if let Some((index, _)) = target {
            self.hit(index);
            return None;
        }
        (next.y >= PLAY_MARGIN).then_some(next)
    }

    pub fn step(&mut self, input: Input, mut first_opaque: impl FnMut(Enemy, i16, i16, i16) -> Option<i16>) {
        self.sound = 0;
        self.pitch = None;
        self.ticks = self.ticks.wrapping_add(1);
        if self.state == State::Dying {
            self.delay -= 1;
            if self.delay == 0 { self.state = State::Over; }
            return;
        }
        if !SG && matches!(self.state, State::BossBlast | State::Victory) {
            self.delay -= 1;
            if self.delay == 0 {
                if self.state == State::BossBlast {
                    self.state = State::Victory;
                    self.delay = VICTORY_TICKS;
                } else {
                    self.launch();
                }
            }
            return;
        }
        let direction = i16::from(input.right)-i16::from(input.left);
        #[cfg(not(feature = "sg24"))]
        {
            let target = if direction < 0 { 0 } else if direction > 0 { 10 } else { NEUTRAL_SHIP_POSE };
            if self.ship_bank < target { self.ship_bank += 1; }
            else if self.ship_bank > target { self.ship_bank -= 1; }
        }
        self.ship_x = (self.ship_x+direction*SHIP_STEP).clamp(PLAY_MARGIN,128-PLAY_MARGIN-i16::from(SHIP_WIDTH));
        if self.state == State::Refill {
            if self.energy < self.refill_target {
                self.energy += 1;
                self.pitch = Some(((self.recovered() - 1) * 8) / self.recovery);
            }
            self.delay -= 1;
            if self.delay == 0 {
                self.wave += 1;
                if self.wave == 18 {
                    self.wave = 0;
                    self.lap = self.lap.saturating_add(1);
                }
                self.resolved = 0;
                self.hits = 0;
                if self.boss_due() {
                    self.state = State::Warning;
                    self.delay = WARNING_TICKS;
                } else {
                    self.launch();
                }
            }
            return;
        }
        if !SG && self.state == State::Warning {
            self.delay -= 1;
            if self.delay == 0 {
                self.state = State::Boss;
                self.boss_health = BOSS_HEALTH;
                self.boss_x = PLAY_MARGIN as u8;
                self.boss_left = false;
                self.shot_delay = 1;
                self.step_enemy_shot();
            }
            return;
        }
        let fighting_boss = !SG && self.state == State::Boss;
        if self.state != State::Wave && !fighting_boss { return; }
        let activated = input.shield && !self.shielding;
        self.shielding = input.shield;
        if self.shielding && (activated || self.ticks & 3 == 0) {
            self.energy = self.energy.saturating_sub(1);
            if self.energy == 0 { self.explode(); return; }
            if activated { self.sound |= SHIELD_SOUND; }
        }
        self.shot_delay = self.shot_delay.saturating_sub(1);
        let mut effects = false;
        for slot in &mut self.slots {
            if let Some(effect) = &mut slot.effect {
                effect.ticks -= 1;
                if effect.ticks == 0 { slot.effect = None; } else { effects = true; }
            }
        }
        if !fighting_boss && self.active() == 0 && !effects {
            self.finish_wave();
            return;
        }
        if self.shots.iter().any(Option::is_some) {
            self.shots = self.shots.map(|shot| shot.and_then(|point| self.step_shot(point, &mut first_opaque)));
        } else if self.shot_delay == 0 && self.energy != 0 {
            self.shots = [CANNON_LEFT, CANNON_RIGHT].map(|cannon| {
                Some(Point { x: self.ship_x + cannon, y: SHIP_Y - 4 })
            });
            self.shot_delay = AUTOFIRE_INTERVAL;
        }
        if fighting_boss { self.advance_boss(); return; }
        if self.active() != 0 { self.advance_enemies(); }
        if self.energy != 0 { self.step_enemy_shot(); }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn bounded_pitch_matches_division_for_every_short_route_and_position() {
        for length in 1..=255u16 {
            for progress in 0..=length {
                let flight = Flight { center: Point::default(), start: 300,
                                      end: 300 + length, offset: 300 + progress };
                assert_eq!(flight.pitch(), ((progress * 8 / length) as u8).min(7));
            }
        }
        assert!(OFFSETS.windows(2).all(|pair| (1..=255).contains(&(pair[1] - pair[0] - 2))));
    }

    #[test]
    fn queues_follow_the_same_route_without_batching_entries_or_exits() {
        for (lap, route) in (0..18).map(|route| (1, route)).chain([(10, 17)]) {
            let mut game = Game::new();
            game.lap = lap;
            game.wave = route;
            game.launch();
            assert_eq!(game.active(), game.total());
            assert_eq!(game.active_slots(), 1);
            let mut lead = Flight::new(route);
            let mut overlapping_flights = false;
            let mut tick = 0;
            while game.active() != 0 {
                let pending = game.pending;
                let resolved = game.resolved;
                for enemy in game.enemies() {
                    assert!(enemy.origin.x >= 0 && enemy.origin.x + i16::from(enemy.size) <= 128);
                    assert!(enemy.origin.y >= 0 && enemy.origin.y + i16::from(enemy.height) <= SHIP_Y);
                }
                if tick <= ENTRY_INTERVAL {
                    let first = game.enemies().next().unwrap();
                    assert_eq!(first.origin, lead.origin(first.size, first.height));
                }
                if tick == ENTRY_INTERVAL {
                    let second = game.enemies().nth(1).unwrap();
                    assert_eq!((game.enemies().next().unwrap().kind, second.kind), (4, 5));
                    assert_eq!(second.origin, Flight::new(route).origin(second.size, second.height));
                }
                overlapping_flights |= game.active_slots() > 1;
                game.energy = 100;
                game.step(Input::default(), |_, _, _, _| None);
                assert!(game.active_slots() <= ACTIVE_LIMIT);
                assert!(game.resolved - resolved <= 1 && pending - game.pending <= 1);
                lead.advance();
                tick = tick.saturating_add(1);
            }
            assert!(overlapping_flights);
            assert_eq!(game.resolved, game.total());
        }
    }

    #[test]
    fn repeats_the_same_enemy_order_within_each_wave() {
        for wave in [8, 10] {
            let mut game = Game::new();
            game.wave = wave;
            game.launch();
            let mut order = [0; 8];
            order[0] = game.enemies().next().unwrap().kind;
            let mut written = 1;
            for _ in 0..8 * ENTRY_INTERVAL {
                // Test admission order independently of damage to the ship.
                game.energy = 100;
                game.step(Input::default(), |_, _, _, _| None);
                if let Some(slot) = game.slots.iter().find(|slot|
                    slot.health != 0 && slot.flight.offset == slot.flight.start)
                {
                    order[written] = slot.kind;
                    written += 1;
                    if written == order.len() { break; }
                }
            }
            assert_eq!(order, [4, 5, 0, 1, 3, 2, 6, 4]);
        }
    }

    #[test]
    fn replaces_the_oldest_enemy_on_the_same_update_at_capacity() {
        let mut game = Game::new();
        game.wave = 10; // A route long enough to fill the screen before an enemy reaches the end.
        game.launch();
        let step = |game: &mut Game| game.step(Input::default(), |_, _, _, _| None);
        for _ in 0..ACTIVE_LIMIT * ENTRY_INTERVAL - 1 { step(&mut game); }
        assert_eq!(game.active_slots(), ACTIVE_LIMIT);
        let pending = game.pending;
        let oldest = game.slots.iter().position(|slot| slot.health != 0).unwrap();
        let newest_kind = ENEMY_ORDER[usize::from(game.next_kind)];
        step(&mut game);
        assert_eq!(game.slots[oldest].health, 0);
        assert_eq!(game.slots[oldest].effect.unwrap().kind, EffectKind::Escape);
        assert_eq!(game.active_slots(), ACTIVE_LIMIT);
        assert_eq!(game.pending, pending - 1);
        assert_eq!(game.energy, 90);
        assert_eq!(game.resolved, 1);
        assert_eq!(game.sound, ESCAPE_SOUND);
        assert!(game.slots.iter().any(|slot| slot.health != 0 && slot.kind == newest_kind
            && slot.flight.offset == slot.flight.start));
    }

    #[test]
    fn blast_and_escape_have_separate_phases_and_do_not_stop_movement() {
        let mut game=Game::new();
        game.start();
        game.slots[0].health=1;
        game.hit(0);
        assert_eq!(game.score,300);
        assert_eq!(game.energy,100);
        assert_eq!(game.effects().next().unwrap().kind,EffectKind::Blast);
        let x=game.ship_x;
        for _ in 0..4 { game.step(Input{right:true,..Input::default()},|_, _, _, _| None); }
        assert_eq!(game.ship_x,x+4*SHIP_STEP);
        assert_eq!(game.effects().next().unwrap().phase(),2);
        while game.active_slots() == 0 { game.step(Input::default(), |_, _, _, _| None); }
        let next = game.slots.iter().position(|slot| slot.health != 0).unwrap();
        game.escape(next);
        assert!(game.energy <= 90);
        assert!(game.effects().any(|effect| effect.kind == EffectKind::Escape));
    }

    #[test]
    fn destroys_award_points_only_after_armor_is_gone() {
        let mut game=Game::new();
        game.start();
        game.slots[0].kind = 0;
        game.slots[0].health = ARMOR[0];
        assert_eq!(game.enemies().next().unwrap().health,2);
        game.hit(0);
        assert_eq!(game.score,0);
        assert_eq!(game.enemies().next().unwrap().health,1);
        game.hit(0);
        assert_eq!(game.score,100);
        assert_eq!(game.energy,100);
        assert_eq!(ARMOR[4],1);
        assert_eq!(ARMOR[6],5);
    }

    #[test]
    fn wave_wrap_adds_enemies_and_lets_player_move_during_refill() {
        let mut game=Game::new();
        game.start();
        game.wave=17;game.energy=5;game.hits=19;game.resolved=19;game.pending=0;game.active_slots=0;game.slots=[Slot::EMPTY;SLOTS];
        game.finish_wave();
        let x=game.ship_x;
        for _ in 0..28 { game.step(Input{right:true,..Input::default()},|_, _, _, _| None); }
        assert_eq!(game.ship_x,(x+28*SHIP_STEP).min(128-PLAY_MARGIN-i16::from(SHIP_WIDTH)));
        assert_eq!((game.state,game.wave,game.lap,game.total(),game.active()),(State::Wave,0,2,20,20));
        assert_eq!((game.energy,game.score),(29,500));
    }

    #[test]
    fn fires_from_both_cannons_with_the_idle_pose() {
        let mut game = Game::new();
        game.start();
        let input = Input::default();
        for _ in 0..ENTRY_INTERVAL { game.step(input, |_, _, _, _| None); }
        game.step(input, |_, _, _, _| None);
        let volley = [CANNON_LEFT, CANNON_RIGHT].map(|cannon| {
            Some(Point { x: game.ship_x + cannon, y: SHIP_Y - 4 })
        });
        assert_eq!(game.shots, volley);
        assert!(if SG { game.ship_pose() < 2 } else { game.ship_pose() == NEUTRAL_SHIP_POSE });
        // An unobstructed shot must clear in time for the next launch.
        for tick in 1..AUTOFIRE_INTERVAL {
            game.step(input, |_, _, _, _| None);
            let y = SHIP_Y - 4 - i16::from(tick) * SHOT_SPEED;
            assert_eq!(game.shots, volley.map(|shot| {
                (y >= PLAY_MARGIN).then(|| Point { y, ..shot.unwrap() })
            }));
        }
        assert_eq!(game.shots, [None; 2]);
        game.step(input, |_, _, _, _| None);
        assert_eq!(game.shots, volley);
        assert!(if SG { game.ship_pose() < 2 } else { game.ship_pose() == NEUTRAL_SHIP_POSE });
    }

    #[test]
    #[cfg(not(feature = "sg24"))]
    fn banks_through_each_pose_and_returns_to_neutral() {
        let mut game = Game::new();
        game.start();
        let clear = |_, _, _, _| None;
        assert_eq!(game.ship_pose(), 5);
        for (input, outward, inward) in [
            (Input { left: true, ..Input::default() }, [4, 3, 2, 1, 0], [1, 2, 3, 4, 5]),
            (Input { right: true, ..Input::default() }, [6, 7, 8, 9, 10], [9, 8, 7, 6, 5]),
        ] {
            for pose in outward {
                game.step(input, clear);
                assert_eq!(game.ship_pose(), pose);
            }
            for pose in inward {
                game.step(Input::default(), clear);
                assert_eq!(game.ship_pose(), pose);
            }
        }
    }

    #[test]
    #[cfg(not(feature = "sg24"))]
    fn kaiju_warns_uses_one_shot_and_unlocks_the_pending_wave() {
        let mut game = Game::new();
        game.lap = 2;
        game.wave = 0; // One-based wave 19 is followed by the second Kaiju.
        game.finish_wave();
        let clear = |_, _, _, _| None;
        for _ in 0..28 { game.step(Input::default(), clear); }
        assert_eq!((game.state, game.wave, game.enemy_shot), (State::Warning, 1, None));
        for _ in 1..WARNING_TICKS {
            game.step(Input::default(), clear);
            assert_eq!(game.state, State::Warning);
        }
        game.step(Input::default(), clear);
        assert_eq!(game.boss().unwrap().health, 20);
        assert_eq!(game.medals(), 0);
        assert_eq!(game.boss_x, PLAY_MARGIN as u8);
        let first_shot = game.enemy_shot.unwrap();
        game.step(Input::default(), clear);
        assert_eq!(game.enemy_shot.unwrap().y, first_shot.y + ENEMY_SHOT_SPEED);
        assert_eq!(game.boss_x, PLAY_MARGIN as u8 + BOSS_STEP);
        game.enemy_shot = None;
        game.step(Input::default(), clear);
        assert_eq!(game.enemy_shot.unwrap().y, first_shot.y);
        game.boss_x = BOSS_LAST_X;
        game.advance_boss();
        assert_eq!(game.boss_x, BOSS_LAST_X - BOSS_STEP);

        game.energy = 15;
        let score = game.score;
        for health in (0..20).rev() {
            let point = Point {
                x: i16::from(game.boss_x + BOSS_WIDTH / 2),
                y: i16::from(BOSS_HEIGHT) + SHOT_SPEED - 1,
            };
            assert_eq!(game.step_shot(point, |_, _, _, bottom| Some(bottom)), None);
            assert_eq!(game.boss_health, health);
        }
        game.advance_boss();
        assert_eq!((game.state, game.wave, game.energy), (State::BossBlast, 1, 100));
        assert_eq!(game.medals(), 1);
        assert_eq!(game.sound, DEATH_SOUND);
        assert_eq!(game.score, score + 8000);
        for _ in 0..EFFECT_TICKS { game.step(Input::default(), clear); }
        assert_eq!(game.state, State::Victory);
        assert_ne!(game.fanfare_step(), 0);
        for _ in 0..VICTORY_TICKS { game.step(Input::default(), clear); }
        assert_eq!(game.state, State::Wave);
        assert_eq!(game.medals(), 1);
        assert_eq!(game.enemy_shot, None);
        assert_eq!(game.active_slots(), 1);
    }

    #[test]
    fn a_hit_consumes_only_its_own_projectile() {
        let mut game = Game::new();
        game.start();
        let enemy = game.enemies().next().unwrap();
        let y = (enemy.origin.y + i16::from(enemy.height)).max(PLAY_MARGIN + SHOT_SPEED);
        game.shots = [Some(Point { x: enemy.origin.x, y }),
                      Some(Point { x: enemy.origin.x + i16::from(enemy.size), y })];
        let survivor_x = game.shots[1].unwrap().x;
        game.step(Input::default(), |_, _, _, bottom| Some(bottom));
        assert_eq!(game.hits, 1);
        assert_eq!(game.score, 300);
        assert_eq!(game.shots, [None, Some(Point { x: survivor_x, y: y - SHOT_SPEED })]);
    }

    #[test]
    fn enemy_fire_aims_at_the_ship_and_becomes_likelier() {
        let mut game = Game::new();
        game.start();
        let first = game.fire_chance();
        game.wave = 8;
        assert!(game.fire_chance() > first);
        let later = game.fire_chance();
        game.lap = 12;
        assert!(game.fire_chance() > later);
        game.random = 2;
        game.step_enemy_shot();
        assert!(game.enemy_shot.is_some());
        game.enemy_shot = Some(Point { x: game.aim_x, y: SHIP_Y - ENEMY_SHOT_SPEED - ENEMY_SHOT_HEIGHT + 1 });
        game.step_enemy_shot();
        assert_eq!(game.energy, 100 - ENEMY_SHOT_DAMAGE);
        assert!(game.enemy_shot.is_none());
    }

    #[test]
    fn enemy_fires_once_from_above_midfield_and_a_replacement_can_fire() {
        let mut game = Game::new();
        game.start();
        let height = i16::from(game.enemy(&game.slots[0]).height);
        // For the unclipped part of a flight, muzzle Y = center Y + 24 + height/2.
        let center_at_limit = ENEMY_FIRE_LIMIT - 24 - height / 2;
        game.slots[0].flight.center.y = center_at_limit;
        game.random = 2;
        game.step_enemy_shot();
        assert_eq!(game.enemy_shot, None);

        game.slots[0].flight.center.y -= 1;
        game.random = 2;
        game.step_enemy_shot();
        assert_eq!(game.enemy_shot.unwrap().y, ENEMY_FIRE_LIMIT - 1);
        game.enemy_shot = None;
        game.random = 2;
        game.step_enemy_shot();
        assert_eq!(game.enemy_shot, None);

        game.admit();
        game.random = 2;
        game.step_enemy_shot();
        assert!(game.enemy_shot.is_some());
        game.enemy_shot = None;
        game.slots[0].health = 0;
        game.pending = 1;
        game.admit();
        game.random = 2;
        game.step_enemy_shot();
        assert!(game.enemy_shot.is_some());
    }

    #[test]
    fn lap_counter_wraps_without_resetting_progress() {
        let mut game = Game::new();
        game.lap = LAP_CYCLE - 1;
        game.wave = 17;
        let total = game.total();
        game.finish_wave();
        for _ in 0..28 { game.step(Input::default(), |_, _, _, _| None); }
        assert_eq!(game.lap_display(), 0);
        assert_eq!(game.medals(), u16::from(SG));
        assert_eq!(game.total(), total + 1);
    }

    #[test]
    fn shield_stops_a_bolt_and_explodes_when_its_energy_runs_out() {
        let mut game = Game::new();
        game.start();
        game.energy = 2;
        game.aim_x = game.ship_x + 2;
        game.enemy_shot = Some(Point { x: game.aim_x, y: SHIP_Y - SHIELD_HEIGHT - 6 });
        let hold = Input { shield: true, ..Input::default() };
        game.step(hold, |_, _, _, _| None);
        assert_eq!(game.energy, 1);
        assert_eq!(game.enemy_shot, None);
        assert_eq!(game.sound, SHIELD_SOUND);
        while game.state == State::Wave { game.step(hold, |_, _, _, _| None); }
        assert_eq!(game.state, State::Dying);
        assert_eq!(game.death_phase(), 0);
        assert_ne!(game.sound & DEATH_SOUND, 0);
        for _ in 0..DEATH_TICKS { game.step(Input::default(), |_, _, _, _| None); }
        assert_eq!(game.state, State::Over);
    }

    #[test]
    fn tenth_wave_medal_is_only_used_in_sg24() {
        let mut game = Game::new();
        game.wave = 9;
        game.finish_wave();
        assert_eq!(game.medals(), u16::from(SG));
        game.wave = 10;
        game.finish_wave();
        assert_eq!(game.medals(), u16::from(SG));
    }

    #[test]
    #[cfg(not(feature = "sg24"))]
    fn kaiju_medals_stack_against_enemy_fire_until_one_damage() {
        let mut game = Game::new();
        game.start();
        for count in 0..=13 {
            assert_eq!(game.medals(), count);
            game.state = State::Wave;
            game.energy = 100;
            game.aim_x = game.ship_x;
            game.enemy_shot = Some(Point {
                x: game.aim_x,
                y: SHIP_Y - ENEMY_SHOT_SPEED - ENEMY_SHOT_HEIGHT + 1,
            });
            game.step_enemy_shot();
            assert_eq!(100 - u16::from(game.energy), (12u16.saturating_sub(count)).max(1));
            game.state = State::Boss;
            game.boss_health = 0;
            game.advance_boss();
        }
        game.start();
        assert_eq!(game.medals(), 0);
    }

    #[test]
    fn small_recovery_moves_one_point_at_a_time_with_rising_notes() {
        let mut game = Game::new();
        game.energy = 80;
        game.hits = 2;
        game.finish_wave();
        assert_eq!(game.recovery, 8);
        for note in 0..8 {
            game.step(Input::default(), |_, _, _, _| None);
            assert_eq!(game.recovered(), note + 1);
            assert_eq!(game.pitch, Some(note));
        }
        game.step(Input::default(), |_, _, _, _| None);
        assert_eq!(game.energy, 88);
        assert_eq!(game.pitch, None);
    }
}
