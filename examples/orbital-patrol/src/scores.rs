//! Ranking and compact, checked disk records shared by the game and I/O overlay.
pub const COUNT: usize = 5;
const ENTRY: usize = 7;
pub const RECORD: usize = 44;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Score {
    pub initials: [u8; 3],
    pub points: u32,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Table(pub [Score; COUNT]);

impl Table {
    pub const EMPTY: Self = Self([Score { initials: *b"---", points: 0 }; COUNT]);

    pub fn rank(&self, points: u32) -> Option<usize> {
        self.0.iter().position(|entry| entry.points < points)
    }

    pub fn insert(&mut self, score: Score) {
        if let Some(index) = self.rank(score.points) {
            self.0.copy_within(index..COUNT - 1, index + 1);
            self.0[index] = score;
        }
    }

    pub fn encode(self, generation: u16) -> [u8; RECORD] {
        let mut bytes = [0; RECORD];
        bytes[..4].copy_from_slice(b"OP01");
        bytes[4..6].copy_from_slice(&generation.to_be_bytes());
        for (row, entry) in bytes[6..41].chunks_exact_mut(ENTRY).zip(self.0) {
            row[..3].copy_from_slice(&entry.initials);
            row[3..].copy_from_slice(&entry.points.to_be_bytes());
        }
        let check = check(&bytes[..42]).to_be_bytes();
        bytes[42..].copy_from_slice(&check);
        bytes
    }

    pub fn decode(bytes: &[u8; RECORD]) -> Option<(Self, u16)> {
        if &bytes[..4] != b"OP01" || check(&bytes[..42]).to_be_bytes() != bytes[42..] {
            return None;
        }
        let mut table = Self::EMPTY;
        let mut last = 999_999;
        for (row, entry) in bytes[6..41].chunks_exact(ENTRY).zip(&mut table.0) {
            let initials = [row[0], row[1], row[2]];
            let points = u32::from_be_bytes([row[3], row[4], row[5], row[6]]);
            if points > last || if points == 0 { initials != *b"---" } else {
                !initials.iter().all(u8::is_ascii_uppercase)
            } {
                return None;
            }
            last = points;
            *entry = Score { initials, points };
        }
        Some((table, u16::from_be_bytes([bytes[4], bytes[5]])))
    }
}

fn check(bytes: &[u8]) -> u16 {
    bytes.iter().fold(0u16, |sum, &byte| sum.rotate_left(1) ^ u16::from(byte))
}

#[cfg(target_arch = "mc6809")]
pub mod mailbox {
    use super::{RECORD, Table};

    // BASIC copies this packet between the low page used by the all-RAM
    // game and the high page used by the ROM-mapped disk overlay.
    #[cfg(feature = "scores-io")]
    const BASE: usize = 0x7f80;
    #[cfg(not(feature = "scores-io"))]
    const BASE: usize = 0x4c80;
    pub const LOAD: u8 = 1;
    pub const SAVE: u8 = 2;
    pub const OVER: u8 = 3;
    pub const SESSION_ONLY: u8 = 1;

    fn read(index: usize) -> u8 {
        unsafe { core::ptr::read_volatile((BASE + index) as *const u8) }
    }

    fn write(index: usize, value: u8) {
        unsafe { core::ptr::write_volatile((BASE + index) as *mut u8, value) }
    }

    pub fn command() -> u8 { read(0) }
    pub fn set_command(value: u8) { write(0, value); }
    pub fn status() -> u8 { read(1) }
    pub fn set_status(value: u8) { write(1, value); }

    pub fn table() -> Table {
        let bytes: [u8; RECORD] = core::array::from_fn(|i| read(8+i));
        Table::decode(&bytes).map_or(Table::EMPTY, |(table, _)| table)
    }

    pub fn set_table(table: Table) {
        for (i, byte) in table.encode(0).into_iter().enumerate() {
            write(8+i, byte);
        }
    }

    pub fn final_score() -> u32 {
        u32::from_be_bytes(core::array::from_fn(|i| read(2+i)))
    }

    pub fn set_final_score(score: u32) {
        for (i, byte) in score.to_be_bytes().into_iter().enumerate() {
            write(2+i, byte);
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn stable_rank_and_checked_round_trip() {
        let mut table = Table::EMPTY;
        for (points, initials) in [(900,*b"AAA"),(500,*b"BBB"),(900,*b"CCC"),(100,*b"DDD"),(1,*b"EEE"),(100,*b"FFF")] {
            table.insert(Score { initials, points });
        }
        assert_eq!(table.0.map(|row| row.initials), [*b"AAA",*b"CCC",*b"BBB",*b"DDD",*b"FFF"]);
        assert_eq!(table.rank(100), None);
        let mut record = table.encode(27);
        assert_eq!(Table::decode(&record), Some((table, 27)));
        record[8] ^= 1;
        assert_eq!(Table::decode(&record), None);
    }
}
