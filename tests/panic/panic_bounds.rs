pub fn run(a: u16, _: u16, _: u16) -> u32 {
    let array = [13u16, 29];
    array[a as usize] as u32
}
