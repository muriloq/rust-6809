//! Rust inline-assembly register contract for the base MC6809 target.
use std::fmt;

use rustc_data_structures::fx::FxIndexSet;
use rustc_span::Symbol;

use super::{InlineAsmArch, InlineAsmType, ModifierInfo};
use crate::spec::{RelocModel, Target};

def_reg_class! {
    Mc6809 Mc6809InlineAsmRegClass {
        reg,
        reg_byte,
        reg_data,
        reg_addr,
        reg_clobber,
    }
}

impl Mc6809InlineAsmRegClass {
    pub fn valid_modifiers(self, _arch: InlineAsmArch) -> &'static [char] { &[] }
    pub fn suggest_class(self, _arch: InlineAsmArch, _ty: InlineAsmType) -> Option<Self> { None }
    pub fn suggest_modifier(self, _arch: InlineAsmArch, _ty: InlineAsmType) -> Option<ModifierInfo> { None }
    pub fn default_modifier(self, _arch: InlineAsmArch) -> Option<ModifierInfo> { None }
    pub fn supported_types(self, _arch: InlineAsmArch) -> &'static [(InlineAsmType, Option<Symbol>)] {
        match self {
            Self::reg => types! { _: I8, I16; },
            Self::reg_byte => types! { _: I8; },
            Self::reg_data | Self::reg_addr => types! { _: I16; },
            Self::reg_clobber => &[],
        }
    }
}

fn y_available(
    _arch: InlineAsmArch, _reloc: RelocModel, _features: &FxIndexSet<Symbol>,
    target: &Target, _is_clobber: bool,
) -> Result<(), &'static str> {
    if target.os.desc() == "os9" {
        Err("y is reserved as the OS-9 frame pointer and cannot be an explicit operand")
    } else {
        Ok(())
    }
}

def_regs! {
    Mc6809 Mc6809InlineAsmReg Mc6809InlineAsmRegClass {
        a: reg_byte, reg = ["a", "A"],
        b: reg_byte, reg = ["b", "B"],
        d: reg_data = ["d", "D"],
        x: reg_addr, reg = ["x", "X"],
        y: reg_addr, reg = ["y", "Y"] % y_available,
        cc: reg_clobber = ["cc", "CC"],
        // LLVM's four call-volatile direct-page word registers. They are
        // clobber-only: no MC6809 instruction can name them as CPU registers.
        rs0: reg_clobber = ["rs0"],
        rs1: reg_clobber = ["rs1"],
        rs2: reg_clobber = ["rs2"],
        rs3: reg_clobber = ["rs3"],

        #error = ["s", "S", "sp", "SP"] =>
            "the stack pointer cannot be used as an operand for inline asm",
        #error = ["u", "U", "fp", "FP"] =>
            "u is reserved for the frame pointer or OS-9 data area; use a generic address register",
        #error = ["pc", "PC"] =>
            "the program counter cannot be used as an operand for inline asm",
        #error = ["dp", "DP"] =>
            "the direct-page register must remain unchanged across inline asm",
        #error = ["e", "f", "w", "q", "v", "md"] =>
            "HD6309 extension registers are not supported by the base MC6809 asm interface",
    }
}

impl Mc6809InlineAsmReg {
    pub fn emit(self, out: &mut dyn fmt::Write, _arch: InlineAsmArch, _modifier: Option<char>) -> fmt::Result {
        out.write_str(self.name())
    }

    pub fn overlapping_regs(self, mut cb: impl FnMut(Self)) {
        cb(self);
        match self {
            Self::a | Self::b => cb(Self::d),
            Self::d => { cb(Self::a); cb(Self::b); }
            _ => {}
        }
    }
}
