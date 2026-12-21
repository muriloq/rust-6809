//! Pure rules. The frontend supplies input snapshots and an opacity query.
include!("../generated/offsets.rs");
const ROUTES: &[u8] = include_bytes!("../generated/routes.bin");
pub const POINTS: [u16; 7] = [100, 150, 200, 250, 300, 350, 400];
pub const SHIP_Y: i16 = 160;
pub const HUD_Y: i16 = 136;
const GAP: u8 = 8;
const PERFECT: u16 = 500;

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
    offset: u16,
}

impl Enemy {
    pub fn origin(self) -> Point {
        let size = if self.kind == 6 { 32 } else { 16 };
        Point { x: self.center.x - size / 2, y: self.center.y - size }
    }

    fn new(route: u8, kind: u8) -> Self {
        let offset = OFFSETS[usize::from(route)];
        let i = usize::from(offset);
        let center = Point { x: i16::from(ROUTES[i]), y: i16::from(ROUTES[i + 1] as i8) };
        Self { center, kind, pose: 0, offset: offset + 2 }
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
    pub enemy: Option<Enemy>,
    pub blast: Option<Point>,
    pub shots: [Option<Point>; 4],
    pub resolved: u8,
    pub hits: u8,
    pub bonus: u16,
    pub recovery: u8,
    pub ticks: u8,
    delay: u8,
    cooldown: u8,
    refill_target: u8,
}

impl Game {
    pub const fn new() -> Self {
        Self {
            state: State::Title, route: 0, lap: 1, score: 0, energy: 100,
            ship_x: 56, enemy: None, blast: None, shots: [None; 4],
            resolved: 0, hits: 0, bonus: 0, recovery: 0, ticks: 0,
            delay: 0, cooldown: 0, refill_target: 100,
        }
    }

    pub fn start(&mut self) {
        *self = Self::new();
        self.state = State::Wave;
    }

    pub fn total(&self) -> u8 {
        (1 + u16::from(self.route) + self.lap.min(19)).min(19) as u8
    }

    fn add(&mut self, points: u16) {
        self.score = (self.score + u32::from(points)).min(999_999);
    }

    fn resolve(&mut self, enemy: Enemy, hit: bool) {
        self.enemy = None;
        self.blast = Some(enemy.center);
        self.resolved += 1;
        self.delay = GAP;
        if hit {
            self.add(POINTS[usize::from(enemy.kind)]);
            self.hits += 1;
            self.energy = self.energy.saturating_sub(5);
            if self.energy == 0 {
                self.state = State::Over;
            }
        }
    }

    fn finish_wave(&mut self) {
        self.state = State::Refill;
        self.shots = [None; 4];
        self.bonus = if self.hits == self.total() { PERFECT } else { 0 };
        self.add(self.bonus);
        self.refill_target = (self.energy + self.hits.saturating_mul(8).min(100)).min(100);
        self.recovery = self.refill_target - self.energy;
        self.delay = 48;
    }

    pub fn step(&mut self, input: Input, mut opaque: impl FnMut(Enemy, Point) -> bool) {
        self.ticks = self.ticks.wrapping_add(1);
        if self.state == State::Refill {
            self.energy = (self.energy + 2).min(self.refill_target);
            if self.delay != 0 {
                self.delay -= 1;
            }
            if self.delay == 0 {
                self.route += 1;
                if self.route == 18 {
                    self.route = 0;
                    self.lap = self.lap.saturating_add(1);
                }
                self.state = State::Wave;
                self.resolved = 0;
                self.hits = 0;
            }
            return;
        }
        if self.state != State::Wave {
            return;
        }
        let direction = i16::from(input.right) - i16::from(input.left);
        self.ship_x = (self.ship_x + direction * 2).clamp(0, 112);
        self.cooldown = self.cooldown.saturating_sub(1);
        if input.fire && self.cooldown == 0 {
            if let Some(free) = self.shots.iter_mut().find(|shot| shot.is_none()) {
                *free = Some(Point { x: self.ship_x + 8, y: HUD_Y - 1 });
                self.cooldown = 8;
            }
        }
        if self.enemy.is_none() {
            if self.delay != 0 {
                self.delay -= 1;
            } else {
                self.blast = None;
                if self.resolved == self.total() {
                    self.finish_wave();
                    return;
                }
                let kind = ((self.lap % 7 + u16::from(self.route + self.resolved) + 6) % 7) as u8;
                self.enemy = Some(Enemy::new(self.route, kind));
            }
        }
        let mut hit = false;
        for shot in &mut self.shots {
            let Some(previous) = *shot else { continue };
            let next = Point { x: previous.x, y: previous.y - 4 };
            if !hit && self.enemy.is_some_and(|enemy| {
                (next.y..=previous.y).any(|y| opaque(enemy, Point { x: next.x, y }))
            }) {
                *shot = None;
                hit = true;
            } else {
                *shot = (next.y >= 0).then_some(next);
            }
        }
        if let Some(mut enemy) = self.enemy {
            if hit {
                self.resolve(enemy, true);
            } else if enemy.advance(self.route) {
                if self.ticks & 7 == 0 {
                    enemy.pose = enemy.pose.wrapping_add(1);
                }
                self.enemy = Some(enemy);
            } else {
                self.resolve(enemy, false);
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn routes_fit_the_playfield_and_finish() {
        for route in 0..18 {
            let mut enemy = Enemy::new(route, 6);
            let mut samples = 0;
            loop {
                assert!((16..=112).contains(&enemy.center.x), "route {route}");
                assert!(enemy.center.y + 32 < HUD_Y, "route {route}");
                if !enemy.advance(route) { break; }
                samples += 1;
            }
            assert!(samples >= 20);
        }
    }

    #[test]
    fn last_tick_hit_wins_but_zero_energy_prevents_bonus() {
        let mut game = Game::new();
        game.start();
        game.energy = 5;
        game.resolved = 1;
        game.hits = 1;
        let mut enemy = Enemy::new(0, 0);
        enemy.offset = OFFSETS[1];
        game.enemy = Some(enemy);
        game.shots[0] = Some(Point { x: 64, y: 60 });
        game.step(Input::default(), |_, _| true);
        assert_eq!((game.state, game.score, game.energy, game.bonus), (State::Over, 100, 0, 0));
        assert_eq!(game.hits, 2);
    }

    #[test]
    fn perfect_wave_refills_then_wraps_without_resetting_score() {
        let mut game = Game::new();
        game.start();
        game.route = 17;
        game.energy = 5;
        game.hits = 19;
        game.resolved = 19;
        game.finish_wave();
        assert_eq!((game.score, game.energy, game.recovery), (500, 5, 95));
        game.step(Input::default(), |_, _| false);
        assert_eq!(game.energy, 7);
        for _ in 1..48 { game.step(Input::default(), |_, _| false); }
        assert_eq!((game.state, game.route, game.lap, game.total(), game.score, game.energy),
                   (State::Wave, 0, 2, 3, 500, 100));
    }

    #[test]
    fn opposing_directions_cancel_and_holding_fire_is_bounded() {
        let mut game = Game::new();
        game.start();
        let input = Input { left: true, right: true, fire: true };
        for _ in 0..32 { game.step(input, |_, _| false); }
        assert_eq!(game.ship_x, 56);
        assert_eq!(game.shots.iter().flatten().count(), 4);
    }

    #[test]
    fn a_missed_enemy_explodes_without_points_or_energy_cost() {
        let mut game = Game::new();
        game.start();
        let mut enemy = Enemy::new(0, 0);
        enemy.offset = OFFSETS[1];
        game.enemy = Some(enemy);
        game.step(Input::default(), |_, _| false);
        assert_eq!((game.score, game.energy, game.resolved, game.hits), (0, 100, 1, 0));
        assert!(game.enemy.is_none());
        assert_eq!(game.blast, Some(enemy.center));
        game.lap = u16::MAX;
        assert_eq!(game.total(), 19);
    }
}
