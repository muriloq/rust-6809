mod case;
fn main() {
    let args: Vec<u16> = std::env::args().skip(1).map(|v| v.parse().unwrap()).collect();
    println!("{}", case::run(args[0], args[1], args[2]));
}
