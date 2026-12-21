//! Motion and animation shared by the two renderers.
use super::Active;
use coco_graphics::{VideoMode, sprite::{Animation, Frame, Sprite}};

struct Actor {
    x: u16,
    y: u16,
    frames: &'static [usize],
    ticks: u16,
}

#[cfg(not(feature = "invaders"))]
const ACTORS: [Actor; 3] = [
    Actor { x: 4, y: 24, frames: &[0, 1, 2], ticks: 4 },
    Actor { x: Active::WIDTH - 20, y: 12, frames: &[3, 4, 5, 6], ticks: 3 },
    Actor { x: Active::WIDTH - 20, y: 116, frames: &[7, 8, 9, 10], ticks: 2 },
];

#[cfg(feature = "invaders")]
const ACTORS: [Actor; 5] = [
    Actor { x: 0, y: 16, frames: &[0, 1, 2, 3], ticks: 4 },
    Actor { x: Active::WIDTH / 3, y: 16, frames: &[4, 5, 6, 7], ticks: 3 },
    Actor { x: Active::WIDTH - 20, y: 16, frames: &[8, 9, 10, 11], ticks: 2 },
    Actor { x: Active::WIDTH / 6, y: 104, frames: &[12, 13, 14, 15], ticks: 4 },
    Actor { x: Active::WIDTH * 2 / 3, y: 104, frames: &[16, 17, 18, 19], ticks: 3 },
];

pub(super) const COUNT: usize = ACTORS.len();

pub(super) fn animations<'a>(frames: &'a [Frame<'a, Active>]) -> [Animation<'a, Active>; COUNT] {
    core::array::from_fn(|i| Animation::new(frames, ACTORS[i].frames, ACTORS[i].ticks, true).unwrap())
}

pub(super) fn sprites<'a>(animations: &'a [Animation<'a, Active>; COUNT]) -> [Sprite<'a, Active>; COUNT] {
    core::array::from_fn(|i| {
        let mut sprite = Sprite::new(&animations[i]);
        sprite.x = i32::from(ACTORS[i].x) * 256;
        sprite.y = i32::from(ACTORS[i].y) * 256;
        sprite.vx = 128;
        sprite.vy = 256;
        sprite
    })
}

pub(super) fn pose(actor: usize, step: u16) -> u8 {
    let spec = &ACTORS[actor];
    spec.frames[usize::from(step / spec.ticks) % spec.frames.len()] as u8
}

pub(super) fn advance(actors: &mut [Sprite<'_, Active>; COUNT], step: &mut u16) {
    // At half a pixel per tick in X and one in Y, the speed reverses at
    // intervals of 8 and 4 ticks respectively, for four pixels of travel.
    for sprite in actors {
        if *step & 7 == 0 {
            sprite.vx = if *step & 8 == 0 { 128 } else { -128 };
        }
        if *step & 3 == 0 {
            sprite.vy = if *step & 4 == 0 { 256 } else { -256 };
        }
        sprite.tick();
    }
    // The motion and animation periods in both scenes divide 48.
    *step += 1;
    if *step == 48 {
        *step = 0;
    }
}

pub(super) fn mailbox_actor(actor: usize, x: u8, y: u8, pose: u8) {
    // Preserve existing offsets and place actors 4 and 5 beyond the status bytes.
    let offset = if actor < 3 { 9 + actor * 3 } else { 32 + (actor - 3) * 3 };
    super::put(offset, x);
    super::put(offset + 1, y);
    super::put(offset + 2, pose);
}
