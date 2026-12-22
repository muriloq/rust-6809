//! One shared route clock. Every slot is populated on the wave's first frame.
use crate::game::Point;

pub const SLOTS: usize = 24;

#[derive(Clone, Copy)]
pub struct Layout {
    compact: bool,
    cols: u8,
    rows: u8,
    slots: u8,
}

impl Layout {
    pub const EMPTY: Self = Self { compact: false, cols: 1, rows: 0, slots: 0 };

    pub fn new(total: u16) -> Self {
        let slots = total.min(SLOTS as u16) as u8;
        let compact = slots > 5;
        let cols = if compact { slots.min(8) } else { slots.max(1) };
        let rows = slots.div_ceil(cols);
        Self { compact, cols, rows, slots }
    }

    pub fn slots(self) -> usize { usize::from(self.slots) }

    pub fn size(self) -> u8 {
        if self.compact { 8 } else { 16 }
    }

    fn cell(self) -> (u8, u8) {
        if self.compact { (12, 18) } else { (24, 34) }
    }

    pub fn height(self) -> u8 {
        if self.rows == 0 { return 0; }
        (self.rows - 1) * self.cell().1 + self.size() * 2
    }

    pub fn anchor(self, route: Point) -> Point {
        let span = (self.cols - 1) * self.cell().0 + self.size();
        let x = ((route.x - 16).clamp(0,96) * i16::from(128 - span) / 96) & !3;
        let y = (route.y + 12).clamp(0,116) * (136 - i16::from(self.height())) / 116;
        Point { x, y }
    }

    pub fn positions(self, anchor: Point) -> Positions {
        let (dx,dy) = self.cell();
        Positions { left:anchor.x, current:anchor, col:0, cols:self.cols,
                    dx:i16::from(dx), dy:i16::from(dy) }
    }
}

pub struct Positions {
    left: i16,
    current: Point,
    col: u8,
    cols: u8,
    dx: i16,
    dy: i16,
}
impl Positions {
    pub fn next(&mut self) -> Point {
        let position = self.current;
        self.col += 1;
        if self.col == self.cols {
            self.col = 0;
            self.current.x = self.left;
            self.current.y += self.dy;
        } else {
            self.current.x += self.dx;
        }
        position
    }
}
