//! A separate EXEC overlay keeps file-system code out of the real-time game.
use coco_runtime::{
    fs::{File, SeekFrom},
    io::{Read, Result, Write},
};
use crate::scores::{RECORD, Table, mailbox};

const PATH: &str = "SCORES.DAT:0";
const SECTOR: u64 = 256;

fn read_slot(file: &mut File, slot: u8) -> Option<(Table,u16)> {
    let mut data = [0; RECORD];
    file.seek(SeekFrom::Start(u64::from(slot) * SECTOR)).ok()?;
    file.read_exact(&mut data).ok()?;
    Table::decode(&data)
}

fn current(file: &mut File) -> Option<(Table,u16,u8)> {
    let first = read_slot(file, 0);
    let second = read_slot(file, 1);
    match (first, second) {
        (Some((a, newer)), Some((b, previous))) => {
            if (newer.wrapping_sub(previous) as i16) >= 0 {
                Some((a,newer,0))
            } else {
                Some((b,previous,1))
            }
        }
        (Some((a,n)), None) => Some((a,n,0)),
        (None, Some((b,n))) => Some((b,n,1)),
        (None, None) => None,
    }
}

fn load() -> Option<Table> {
    let mut file = File::open(PATH).ok()?;
    current(&mut file).map(|(table,_,_)| table)
}

fn save(table: Table) -> Result<()> {
    let mut file = File::options().read(true).write(true).open(PATH)
        .or_else(|_| File::options().read(true).write(true).create_new(true).open(PATH))?;
    let (generation, slot) = current(&mut file).map_or((0,0), |(_,n,slot)| (n.wrapping_add(1),1-slot));
    file.seek(SeekFrom::Start(u64::from(slot) * SECTOR))?;
    file.write_all(&table.encode(generation))?;
    file.flush()?;
    file.close()?;
    let mut file = File::open(PATH)?;
    if read_slot(&mut file,slot) != Some((table,generation)) {
        return Err(coco_runtime::io::Error::InvalidInput);
    }
    file.close()
}

pub fn run() {
    match mailbox::command() {
        mailbox::LOAD => {
            mailbox::set_table(load().unwrap_or(Table::EMPTY));
            mailbox::set_status(0);
            mailbox::set_command(0);
        }
        mailbox::SAVE => {
            let status = if save(mailbox::table()).is_ok() { 0 } else { mailbox::SESSION_ONLY };
            mailbox::set_status(status);
            mailbox::set_command(mailbox::OVER);
        }
        _ => {}
    }
}
