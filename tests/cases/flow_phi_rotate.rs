pub fn run(a: u16, b: u16, c: u16) -> u32 {
    let (mut x, mut y, mut z) = (a, b, a ^ b ^ 0xa55a);
    for i in 0..(c & 31) {
        (x, y, z) = (y, z, x);
        x = x.wrapping_add(i ^ 0x101);
        y = y.rotate_left(3) ^ x;
        z = z.wrapping_sub(y).rotate_left(1);
    }
    let (hi, lo) = match (c >> 5) % 3 { 0 => (x, y), 1 => (y, z), _ => (z, x) };
    ((hi as u32) << 16) | lo as u32
}
