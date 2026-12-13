// Independently implemented CRC-16/CCITT-FALSE: polynomial 0x1021, no reflection.
static CHECK: [u8; 9] = *b"123456789";
#[inline(never)]
fn update(mut crc: u16, byte: u8) -> u16 {
    crc ^= (byte as u16) << 8;
    for _ in 0..8 { crc = if crc & 0x8000 != 0 { (crc << 1) ^ 0x1021 } else { crc << 1 }; }
    crc
}
#[inline(never)]
#[unsafe(export_name="kernel_run")]
pub extern "C" fn run(a: u16, b: u16, c: u16) -> u32 {
    let mut crc = 0xffff ^ a;
    if c & 1 == 0 {
        for i in 0..(b % 10) { crc = update(crc, CHECK[i as usize]); }
    } else {
        for i in 0..(b % 257) { crc = update(crc, (i as u8) ^ c as u8); }
    }
    crc as u32
}
