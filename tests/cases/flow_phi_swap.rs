pub fn run(a: u16, b: u16, c: u16) -> u32 {
    let (mut x, mut y) = (a, b);
    for i in 0..(c & 31) {
        (x, y) = (y, x);
        x = x.wrapping_add(i ^ 0x101);
        y = y.rotate_left(3) ^ x;
    }
    ((x as u32) << 16) | y as u32
}
