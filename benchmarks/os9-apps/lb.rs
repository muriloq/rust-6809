#![no_std]
#![no_main]

extern crate alloc;

use alloc::vec::Vec;
mod support;
use support::{Args, File, Result, entry};

const MAGIC: [u8; 4] = [0x62, 0xcd, 0x23, 0x87];
const HEADER_BYTES: usize = 28;
const REFERENCE_BYTES: usize = 3;

fn word(bytes: &[u8]) -> usize {
    u16::from_be_bytes([bytes[0], bytes[1]]) as usize
}

fn name(input: &mut File, output: &mut Vec<u8>) -> Result {
    output.clear();
    loop {
        match input.byte()? {
            Some(0) => return Ok(()),
            Some(byte) if output.len() < 255 => output.push(byte),
            _ => return Err(b"invalid ROF name"),
        }
    }
}

fn copy(input: &mut File, output: &mut File, mut length: usize) -> Result {
    let mut buffer = [0; 128];
    while length > 0 {
        let count = length.min(buffer.len());
        input.read_exact(&mut buffer[..count])?;
        output.raw(&buffer[..count])?;
        length -= count;
    }
    Ok(())
}

fn count(input: &mut File, output: &mut File) -> Result<usize> {
    let mut serialized = [0; 2];
    input.read_exact(&mut serialized)?;
    output.raw(&serialized)?;
    Ok(word(&serialized))
}

fn read_references(input: &mut File, output: &mut File) -> Result {
    let entries = count(input, output)?;
    let bytes = entries
        .checked_mul(REFERENCE_BYTES)
        .ok_or(b"ROF reference table is too large" as &[u8])?;
    copy(input, output, bytes)
}

fn run(args: Args<'_>) -> Result {
    let path = args.get(0).ok_or(b"usage: lb archive" as &[u8])?;
    if args.get(1).is_some() {
        return Err(b"usage: lb archive");
    }
    let mut input = File::read_file(path)?;
    let mut listing = File::create(b"modlist")?;
    let mut bytes = [0; HEADER_BYTES];
    let mut symbol = Vec::new();
    let mut output_path = Vec::new();
    while let Some(first) = input.byte()? {
        bytes[0] = first;
        input.read_exact(&mut bytes[1..])?;
        if bytes[..4] != MAGIC {
            return Err(b"invalid ROF signature");
        }
        let initialized = word(&bytes[18..])
            .checked_add(word(&bytes[20..]))
            .and_then(|size| size.checked_add(word(&bytes[22..])))
            .ok_or(b"ROF payload is too large" as &[u8])?;
        name(&mut input, &mut symbol)?;
        if symbol.is_empty()
            || !symbol
                .iter()
                .all(|&ch| ch.is_ascii_alphanumeric() || b"_.$-".contains(&ch))
        {
            return Err(b"invalid ROF module file name");
        }
        output_path.clear();
        output_path.extend_from_slice(b"X.");
        output_path.extend_from_slice(&symbol);
        output_path.extend_from_slice(b".r");
        let mut output = File::create(&output_path)?;
        output.raw(&bytes)?;
        output.raw(&symbol)?;
        output.raw(b"\0")?;
        listing.raw(&symbol)?;
        listing.text(b"\n")?;
        for _ in 0..count(&mut input, &mut output)? {
            name(&mut input, &mut symbol)?;
            output.raw(&symbol)?;
            output.raw(b"\0")?;
            listing.raw(b"        ")?;
            listing.raw(&symbol)?;
            listing.text(b"\n")?;
            copy(&mut input, &mut output, REFERENCE_BYTES)?;
        }
        copy(&mut input, &mut output, initialized)?;
        for _ in 0..count(&mut input, &mut output)? {
            name(&mut input, &mut symbol)?;
            output.raw(&symbol)?;
            output.raw(b"\0")?;
            read_references(&mut input, &mut output)?;
        }
        read_references(&mut input, &mut output)?;
        output.finish()?;
    }
    listing.finish()
}

entry!(run);
