//! Runtime-selected witnesses; the host implements independent Rust oracles.
#[cfg(target_arch = "mc6809")]
use core::arch::{asm, global_asm, naked_asm};

#[cfg(target_arch = "mc6809")]
global_asm!(
    ".section .text.asm_global_increment,\"ax\",@progbits",
    ".globl asm_global_increment",
    "asm_global_increment:", "leax {amount},x", "rts", amount = const 13,
);

#[cfg(target_arch = "mc6809")]
unsafe extern "C" { fn asm_global_increment(value: u16) -> u16; }

#[cfg(target_arch = "mc6809")]
#[unsafe(naked)]
unsafe extern "C" fn naked_increment(_value: u16) -> u16 {
    naked_asm!("leax {amount},x", "rts", amount = const 17);
}

#[cfg(target_arch = "mc6809")]
#[inline(never)]
extern "C" fn call_target(value: u16) -> u16 {
    // A native callee can overwrite every LLVM direct-page word register.
    unsafe {
        asm!("ldd #23205", "std <__rs0", "std <__rs1", "std <__rs2", "std <__rs3",
             out("d") _, out("rs0") _, out("rs1") _, out("rs2") _, out("rs3") _);
    }
    value.wrapping_mul(3).wrapping_add(7)
}

#[inline(never)]
pub fn exercise(a: u16, b: u16, c: u16) -> u32 {
    #[cfg(target_arch = "mc6809")]
    unsafe {
        match c & 31 {
            0 => {
                let mut value = a;
                asm!("add{value} #37", value = inout(reg_data) value, options(nomem, nostack));
                return value as u32;
            }
            1 => {
                let mut value = a as u8;
                asm!("inc{value}", value = inout(reg_byte) value, options(nomem, nostack));
                return value as u32;
            }
            2 => {
                let value: u16;
                asm!("lea{value} 3,{value}", value = inlateout(reg_addr) a => value,
                     options(nomem, nostack));
                return value as u32;
            }
            3 => {
                let value: u16;
                asm!("leax 9,x", inout("x") a => value, options(nomem, nostack));
                return value as u32;
            }
            4 => {
                let value: u16;
                asm!("eora #90", "eorb #165", in("a") (a >> 8) as u8,
                     in("b") b as u8, lateout("d") value, options(nomem, nostack));
                return value as u32;
            }
            5 => {
                let (hi, lo): (u8, u8);
                asm!("eora #90", "eorb #165", in("d") a,
                     lateout("a") hi, lateout("b") lo, options(nomem, nostack));
                return ((hi as u32) << 8) | lo as u32;
            }
            6 => {
                let words = [a, b];
                let value: u16;
                asm!("ldd ,x", in("x") words.as_ptr().add((b & 1) as usize),
                     lateout("d") value, options(readonly, nostack));
                return value as u32;
            }
            7 => {
                let live = ((a as u32) << 16) | b as u32;
                let live = live.wrapping_mul(17).rotate_left(5);
                let value: u16;
                asm!("lbsr {callee}", callee = sym call_target,
                     inlateout("x") a ^ b => value, clobber_abi("C"));
                return live.wrapping_add(value as u32);
            }
            8 => {
                let mut value = a;
                asm!("addd #{amount}", amount = const 37, inout("d") value,
                     options(pure, nomem, nostack));
                // A discarded pure computation must be removable.
                let unused: u16;
                asm!("ldd #4444", out("d") unused, options(pure, nomem, nostack));
                let _ = unused;
                return value as u32;
            }
            9 => {
                // asm-goto / Rust label operands, with a runtime branch.
                asm!("bita #1", "lbne {odd}", in("a") a as u8,
                     odd = label { return 91; }, options(nomem, nostack));
                return 90;
            }
            10 => return asm_global_increment(a) as u32,
            11 => return naked_increment(a) as u32,
            12 => {
                let mut value = a;
                asm!("lea{value} 3,{value}", value = inout(reg) value,
                     options(nomem, nostack));
                return value as u32;
            }
            13 => {
                let value: u16;
                // Early output must not reuse the still-needed input register.
                asm!("ld{dest} #1", "pshs {source}", "ld{dest} ,s++",
                     source = in(reg) a, dest = out(reg) value, options(nomem));
                return value as u32;
            }
            14 => {
                asm!("nop", options(raw, nomem, nostack, preserves_flags));
                let mut value = a;
                #[cfg(not(target_os = "os9"))]
                asm!("leay 11,y", inout("Y") value, options(nomem, nostack));
                #[cfg(target_os = "os9")]
                asm!("leax 11,x", inout("x") value, options(nomem, nostack));
                return value as u32;
            }
            16 => {
                let (sum, carry) = a.overflowing_add(b);
                asm!("andcc #254", options(nomem, nostack));
                return ((sum as u32) << 16) | carry as u32;
            }
            17 => {
                let smaller = a < b;
                asm!("orcc #1", out("cc") _, options(nomem, nostack));
                return smaller as u32;
            }
            18 => {
                let flags: u8;
                let rhs = b;
                asm!("addd ,x", "tfr cc,b", in("d") a, in("x") &rhs,
                     lateout("a") _, lateout("b") flags, options(readonly, nostack));
                return (flags & 1) as u32;
            }
            19 => {
                let mut value: u16;
                asm!("addd #37", "bita #1", "lbne {odd}", inout("d") a => value,
                     odd = label { return (value as u32) | 0x10000; },
                     options(nomem, nostack));
                return value as u32;
            }
            20 => {
                let mut value = a;
                asm!("lea{value} 3,{value}", "cmp{value} #32768", "lbhs {upper}",
                     value = inout(reg_addr) value,
                     upper = label { return (value as u32) | 0x10000; },
                     options(nomem, nostack));
                return value as u32;
            }
            _ => {
                let value: u8;
                // ABI clobbers must retain B even though A is an output.
                asm!("lda #90", "ldb #165", "ldx #1234", lateout("a") value,
                     clobber_abi("system"), options(nomem, nostack));
                return ((a as u32) << 16) | ((b as u32) << 8) | value as u32;
            }
        }
    }
    #[cfg(not(target_arch = "mc6809"))]
    match c & 31 {
        0 | 8 => a.wrapping_add(37) as u32,
        1 => (a as u8).wrapping_add(1) as u32,
        2 | 12 => a.wrapping_add(3) as u32,
        3 => a.wrapping_add(9) as u32,
        4 => ((((a >> 8) as u8 ^ 90) as u32) << 8) | ((b as u8 ^ 165) as u32),
        5 => (a ^ 0x5aa5) as u32,
        6 => (if b & 1 == 0 { a } else { b }) as u32,
        7 => (((a as u32) << 16) | b as u32).wrapping_mul(17).rotate_left(5)
            .wrapping_add((a ^ b).wrapping_mul(3).wrapping_add(7) as u32),
        9 => 90 + (a & 1) as u32,
        10 => a.wrapping_add(13) as u32,
        11 => a.wrapping_add(17) as u32,
        13 => a as u32,
        14 => a.wrapping_add(11) as u32,
        16 => { let (sum, carry) = a.overflowing_add(b); ((sum as u32) << 16) | carry as u32 }
        17 => (a < b) as u32,
        18 => a.overflowing_add(b).1 as u32,
        19 => { let value = a.wrapping_add(37); (value as u32) | if value & 0x100 != 0 { 0x10000 } else { 0 } }
        20 => { let value = a.wrapping_add(3); (value as u32) | if value >= 32768 { 0x10000 } else { 0 } }
        _ => ((a as u32) << 16) | ((b as u32) << 8) | 90,
    }
}

pub fn run(a: u16, b: u16, c: u16) -> u32 { exercise(a, b, c) }
