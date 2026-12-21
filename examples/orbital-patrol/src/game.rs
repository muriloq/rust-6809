//! Pure rules. The frontend supplies input snapshots and an opacity query.
include!("../generated/offsets.rs");
const ROUTES: &[u8] = include_bytes!("../generated/routes.bin");
pub const POINTS: [u16; 7] = [100, 150, 200, 250, 300, 350, 400];
pub const ARMOR: [u8; 7] = [2, 3, 4, 3, 1, 2, 5];
pub const SHIP_Y: i16 = 136;
pub const HUD_Y: i16 = 168;
pub const SHOT_SOUND: u8 = 1;
pub const HIT_SOUND: u8 = 2;
pub const ESCAPE_SOUND: u8 = 4;
pub const FORMATION: usize = 3;
const GAP: u8 = 8;
const PERFECT: u16 = 500;
const SHOT_SPEED: i16 = 20;

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct Point {
    pub x: i16,
    pub y: i16,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum State {
    Title,
    Wave,
    Refill,
    Initials,
    Over,
}

#[derive(Clone, Copy)]
pub struct Enemy {
    pub center: Point,
    pub kind: u8,
    pub pose: u8,
    pub health: u8,
}

impl Enemy {
    pub fn origin(self) -> Point {
        let size = if self.kind == 6 { 32 } else { 16 };
        Point { x: self.center.x - size / 2, y: self.center.y - size }
    }
}

#[derive(Clone, Copy, Default)]
struct Flight {
    center: Point,
    offset: u16,
}

impl Flight {
    fn new(route: u8) -> Self {
        let i = usize::from(OFFSETS[usize::from(route)]);
        let center = Point { x: i16::from(ROUTES[i]), y: i16::from(ROUTES[i + 1] as i8) };
        Self { center, offset: (i + 2) as u16 }
    }

    fn advance(&mut self, route: u8) -> bool {
        if self.offset == OFFSETS[usize::from(route) + 1] {
            return false;
        }
        let delta = ROUTES[usize::from(self.offset)];
        self.center.x += i16::from((delta as i8) >> 4);
        self.center.y += i16::from(((delta << 4) as i8) >> 4);
        self.offset += 1;
        true
    }

    fn pitch(self, route: u8) -> u8 {
        let start = OFFSETS[usize::from(route)] + 2;
        let length = OFFSETS[usize::from(route) + 1] - start;
        (((self.offset - start) * 8 / length) as u8).min(7)
    }
}

#[derive(Clone, Copy, Default)]
pub struct Input {
    pub left: bool,
    pub right: bool,
    pub fire: bool,
}

pub struct Game {
    pub state: State,
    pub route: u8,
    pub lap: u16,
    pub score: u32,
    pub energy: u8,
    pub ship_x: i16,
    pub enemies: [Option<Enemy>; FORMATION],
    pub blast: Option<Point>,
    pub shot: Option<Point>,
    pub resolved: u16,
    pub hits: u16,
    pub bonus: u16,
    pub recovery: u8,
    pub ticks: u8,
    pub sound: u8,
    pub pitch: Option<u8>,
    flight: Flight,
    launched: u16,
    formation_len: u8,
    delay: u8,
    blast_ticks: u8,
    firing: u8,
    refill_target: u8,
}

impl Game {
    pub const fn new() -> Self {
        Self {
            state: State::Title, route: 0, lap: 1, score: 0, energy: 100,
            ship_x: 56, enemies: [None; FORMATION], blast: None, shot: None,
            resolved: 0, hits: 0, bonus: 0, recovery: 0, ticks: 0,
            sound: 0, pitch: None, flight: Flight { center: Point { x: 0, y: 0 }, offset: 0 },
            launched: 0, formation_len: 0, delay: 0, blast_ticks: 0, firing: 0,
            refill_target: 100,
        }
    }

    pub fn start(&mut self) {
        *self = Self::new();
        self.state = State::Wave;
    }

    pub fn total(&self) -> u16 {
        (self.lap - 1).saturating_mul(18).saturating_add(u16::from(self.route) + 2)
    }

    pub fn ship_pose(&self) -> u8 {
        match self.firing {
            0 => (self.ticks >> 2) & 1,
            1..=4 => 3,
            _ => 2,
        }
    }

    fn add(&mut self, points: u16) {
        self.score = (self.score + u32::from(points)).min(999_999);
    }

    fn destroy(&mut self, enemy: Enemy) {
        self.resolved += 1;
        self.add(POINTS[usize::from(enemy.kind)]);
        self.hits += 1;
        self.blast = Some(enemy.center);
        self.blast_ticks = 6;
        self.sound |= HIT_SOUND;
    }

    fn escape(&mut self) {
        let mut count = 0;
        for entry in &mut self.enemies {
            if entry.take().is_some() { count += 1; }
        }
        self.resolved += u16::from(count);
        self.energy = self.energy.saturating_sub(count * 5);
        self.sound |= ESCAPE_SOUND;
        if self.energy == 0 { self.state = State::Over; }
    }

    fn finish_wave(&mut self) {
        self.state = State::Refill;
        self.shot = None;
        self.bonus = if self.hits == self.total() { PERFECT } else { 0 };
        self.add(self.bonus);
        self.refill_target = (self.energy + (self.hits.min(13) as u8 * 8).min(100)).min(100);
        self.recovery = self.refill_target - self.energy;
        self.delay = 48;
    }

    fn position_formation(&mut self) {
        // Keep the packed rectangles distinct. Compress the horizontal
        // excursion to fit the group while retaining the supplied vertical path.
        let spread = (self.formation_len - 1) * 28;
        let start_x = 16 + ((self.flight.center.x - 16) * i16::from(96 - spread)) / 96;
        let mut x = start_x;
        for entry in &mut self.enemies {
            if let Some(enemy) = entry {
                enemy.center = Point { x, y: self.flight.center.y };
                enemy.pose = self.ticks >> 3;
            }
            x += 28;
        }
    }

    fn launch(&mut self, remaining: u16) {
        // A multiple-of-three remainder plus one gets two pairs instead
        // of leaving a single enemy at the very end of the wave.
        self.formation_len = if remaining == 4 { 2 } else { remaining.min(FORMATION as u16) as u8 };
        self.flight = Flight::new(self.route);
        for slot in 0..usize::from(self.formation_len) {
            let kind = ((self.total() - 2) % 7 + self.launched % 7) % 7;
            self.enemies[slot] = Some(Enemy {
                center: self.flight.center, kind: kind as u8, pose: 0, health: ARMOR[usize::from(kind)],
            });
            self.launched += 1;
        }
    }

    pub fn step(&mut self, input: Input, mut opaque: impl FnMut(Enemy, Point) -> bool) {
        self.sound = 0;
        self.pitch = None;
        self.ticks = self.ticks.wrapping_add(1);
        self.firing = self.firing.saturating_sub(1);
        self.blast_ticks = self.blast_ticks.saturating_sub(1);
        if self.blast_ticks == 0 { self.blast = None; }
        if self.state == State::Refill {
            self.energy = (self.energy + 2).min(self.refill_target);
            self.delay = self.delay.saturating_sub(1);
            if self.delay == 0 {
                self.route += 1;
                if self.route == 18 {
                    self.route = 0;
                    self.lap = self.lap.saturating_add(1);
                }
                self.state = State::Wave;
                self.resolved = 0;
                self.hits = 0;
                self.launched = 0;
            }
            return;
        }
        if self.state != State::Wave { return; }
        let direction = i16::from(input.right) - i16::from(input.left);
        self.ship_x = (self.ship_x + direction).clamp(0, 112);
        let fired = input.fire && self.shot.is_none();
        if fired {
            self.shot = Some(Point { x: self.ship_x + 8, y: SHIP_Y - 4 });
            self.firing = 8;
            self.sound |= SHOT_SOUND;
        }
        if self.enemies.iter().all(Option::is_none) {
            if self.delay != 0 {
                self.delay -= 1;
            } else if self.launched == self.total() {
                self.finish_wave();
                return;
            } else {
                self.launch(self.total() - self.launched);
                self.position_formation();
            }
        }
        if let Some(previous) = self.shot.filter(|_| !fired) {
            let next = Point { x: previous.x, y: previous.y - SHOT_SPEED };
            self.shot = (next.y >= 0).then_some(next);
            for entry in &mut self.enemies {
                let Some(enemy) = entry.as_mut() else { continue };
                let size = if enemy.kind == 6 { 32 } else { 16 };
                let top = enemy.center.y - size;
                if (next.x - enemy.center.x + size / 2) as u16 >= size as u16 { continue; }
                let bottom = previous.y.min(top + 2 * size - 1);
                let start = next.y.max(top).max(0);
                if (start..=bottom).rev().any(|y| opaque(*enemy, Point { x: next.x, y })) {
                    self.shot = None;
                    enemy.health -= 1;
                    if enemy.health == 0 {
                        let hit = entry.take().unwrap();
                        self.destroy(hit);
                        if self.enemies.iter().all(Option::is_none) { self.delay = GAP; }
                    }
                    break;
                }
            }
        }
        if self.enemies.iter().any(Option::is_some) {
            self.pitch = Some(self.flight.pitch(self.route));
            if self.flight.advance(self.route) {
                self.position_formation();
            } else {
                self.escape();
                self.pitch = None;
                self.delay = GAP;
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn routes_fit_the_playfield_and_pitch_only_increases() {
        for route in 0..18 {
            let mut flight = Flight::new(route);
            let mut samples = 0;
            let mut pitch = 0;
            loop {
                assert!((16..=112).contains(&flight.center.x), "route {route}");
                assert!(flight.center.y + 32 < SHIP_Y, "route {route}");
                let next = flight.pitch(route);
                assert!(next >= pitch);
                pitch = next;
                if !flight.advance(route) { break; }
                samples += 1;
            }
            assert!(samples >= 20);
            assert_eq!(pitch, 7);
        }
    }

    #[test]
    fn formation_launches_together_and_keeps_lane_padding() {
        let mut game = Game::new();
        game.start();
        game.route = 2;
        game.step(Input::default(), |_, _| false);
        assert_eq!(game.enemies.iter().flatten().count(), 2);
        let [Some(a), Some(b), None] = game.enemies else { panic!("expected two enemies"); };
        assert_eq!(a.center.x + 28, b.center.x);
        assert_eq!(a.center.y, b.center.y);
    }

    #[test]
    fn bullets_hit_armor_then_award_points_without_costing_energy() {
        let mut game = Game::new();
        game.start();
        game.flight = Flight::new(0);
        game.formation_len = 2;
        game.launched = 2;
        game.enemies[0] = Some(Enemy { center: Point { x: 50, y: 75 }, kind: 6, pose: 0, health: ARMOR[6] });
        game.flight.center = Point { x: 63, y: 75 };
        for remaining in (0..5).rev() {
            let enemy = game.enemies[0].unwrap();
            game.shot = Some(Point { x: enemy.center.x, y: enemy.center.y + 3 });
            game.step(Input::default(), |_, _| true);
            assert!(game.shot.is_none());
            assert_eq!(game.enemies[0].map_or(0, |e| e.health), remaining);
            assert_eq!(game.energy, 100);
            assert_eq!(game.score, if remaining == 0 { 400 } else { 0 });
        }
        assert_eq!(ARMOR[4], 1);
        assert_eq!(game.sound, HIT_SOUND);
    }

    #[test]
    fn simultaneous_escapes_cost_energy_and_end_the_game_at_zero() {
        let mut game = Game::new();
        game.start();
        game.step(Input::default(), |_, _| false);
        game.flight.offset = OFFSETS[1];
        game.energy = 10;
        game.step(Input::default(), |_, _| false);
        assert_eq!((game.state, game.score, game.energy, game.resolved), (State::Over, 0, 0, 2));
        assert_eq!(game.sound, ESCAPE_SOUND);
    }

    #[test]
    fn wave_count_keeps_increasing_when_the_route_wraps() {
        let mut game = Game::new();
        game.start();
        game.route = 17;
        game.energy = 5;
        game.hits = 19;
        game.resolved = 19;
        game.finish_wave();
        assert_eq!((game.score, game.energy, game.recovery), (500, 5, 95));
        for _ in 0..48 { game.step(Input::default(), |_, _| false); }
        assert_eq!((game.state, game.route, game.lap, game.total(), game.score, game.energy),
                   (State::Wave, 0, 2, 20, 500, 100));
        game.lap = u16::MAX;
        assert_eq!(game.total(), u16::MAX);
    }

    #[test]
    fn only_one_shot_leaves_the_ship_and_triggers_the_firing_frames() {
        let mut game = Game::new();
        game.start();
        let input = Input { left: true, right: true, fire: true };
        game.step(input, |_, _| false);
        let first = game.shot.unwrap();
        assert_eq!(game.sound, SHOT_SOUND);
        assert_eq!(first.y, SHIP_Y - 4);
        assert_eq!(game.ship_pose(), 2);
        game.step(input, |_, _| false);
        assert_eq!(game.sound, 0);
        assert_eq!(game.shot.unwrap().y, first.y - SHOT_SPEED);
        assert_eq!(game.ship_x, 56);
        game.step(Input { right: true, ..Input::default() }, |_, _| false);
        assert_eq!(game.ship_x, 57);
        for _ in 0..2 { game.step(Input::default(), |_, _| false); }
        assert_eq!(game.ship_pose(), 3);
    }

    #[test]
    fn groups_never_leave_a_lone_enemy_queued() {
        for total in 2..=100 {
            let mut game = Game::new();
            while game.launched < total {
                game.launch(total - game.launched);
                assert!((2..=3).contains(&game.formation_len));
                game.enemies = [None; FORMATION];
            }
            assert_eq!(game.launched, total);
        }
    }
}
