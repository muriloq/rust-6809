#!/usr/bin/env python3
"""Apply the small rustc integration to the exact source revision in toolchain.lock.json."""
from pathlib import Path
import difflib
import tarfile

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / ".sources/rust"


def main():
    changes = {}
    originals = {}
    with tarfile.open(ROOT / ".tools/rust.tar.gz") as archive:
        prefix = archive.getnames()[0].split('/')[0]
        for name in ["compiler/rustc_llvm/build.rs", "compiler/rustc_llvm/src/lib.rs",
                     "compiler/rustc_target/src/callconv/mod.rs",
                     "compiler/rustc_target/src/asm/mod.rs",
                     "compiler/rustc_span/src/symbol.rs",
                     "compiler/rustc_codegen_llvm/src/asm.rs",
                     "library/core/src/ffi/primitives.rs",
                     "library/core/src/fmt/num.rs",
                     "compiler/rustc_llvm/llvm-wrapper/PassWrapper.cpp",
                     "compiler/rustc_codegen_llvm/src/llvm_util.rs",
                     "compiler/rustc_codegen_llvm/src/attributes.rs",
                     "compiler/rustc_codegen_llvm/src/back/write.rs",
                     "compiler/rustc_codegen_ssa/src/back/write.rs",
                     "compiler/rustc_session/src/options.rs"]:
            originals[name] = archive.extractfile(prefix + '/' + name).read().decode()

    def edit(name, old, new):
        path = SOURCE / name
        base = originals.get(name, path.read_text())
        text = changes.get(name, (base, base))[1]
        if old not in text and new in text:
            return
        if text.count(old) != 1:
            raise RuntimeError(f"unexpected pinned source: {name}: {old!r}")
        changes[name] = (changes.get(name, (text, text))[0], text.replace(old, new))

    # Debug applications still need a size-optimized standard library on a
    # 64 KiB machine. Keep rustc/MIR at O0, protect functions owned by the
    # application using LLVM optnone+noinline, and run Oz on dependencies.
    # DefId ownership also handles generic functions and application closures;
    # no symbol-name heuristic or source rewriting is involved.
    compact_files = ["compiler/rustc_session/src/options.rs",
                     "compiler/rustc_codegen_ssa/src/back/write.rs",
                     "compiler/rustc_codegen_llvm/src/attributes.rs",
                     "compiler/rustc_codegen_llvm/src/back/write.rs"]
    edit(compact_files[0], '    maximal_hir_to_mir_coverage: bool =',
         '''    mc6809_compact_std: bool = (false, parse_bool, [TRACKED],
        "at MC6809 O0, optimize dependencies for size while preserving local functions with optnone"),
    maximal_hir_to_mir_coverage: bool =''')
    predicate = '''sess.opts.unstable_opts.mc6809_compact_std
            && sess.opts.optimize == rustc_session::config::OptLevel::No
            && matches!(&sess.target.arch, rustc_target::spec::Arch::Other(name) if name == "mc6809")'''
    edit(compact_files[1], '        let opt_level_and_size = if_regular!(Some(sess.opts.optimize), None);',
         '''        let llvm_level = if ''' + predicate + ''' {
            config::OptLevel::SizeMin
        } else { sess.opts.optimize };
        let opt_level_and_size = if_regular!(Some(llvm_level), None);''')
    edit(compact_files[3], '    let opt_level = to_llvm_opt_level(optlvl);',
         '''    let optlvl = if ''' + predicate + ''' {
        config::OptLevel::SizeMin
    } else { optlvl };
    let opt_level = to_llvm_opt_level(optlvl);''')
    edit(compact_files[2], '    match codegen_fn_attrs.optimize {',
         '''    let compact_debug = ''' + predicate + ''';
    let protect_application = compact_debug && instance.is_some_and(|i| i.def_id().is_local());
    match if protect_application { OptimizeAttr::DoNotOptimize } else { codegen_fn_attrs.optimize } {''')
    edit(compact_files[2], '''    if let Some(instance) = instance {
        to_add.extend(inline_attr(cx, tcx, instance, codegen_fn_attrs));
    }''', '''    if protect_application {
        // Preserve application bodies even during the shared LTO Oz pipeline.
        // LLVM's optnone also selects unoptimized machine code generation.
        to_add.push(llvm::AttributeKind::NoInline.create_attr(cx.llcx));
    } else {
        if compact_debug && codegen_fn_attrs.optimize != OptimizeAttr::DoNotOptimize {
            to_add.push(llvm::AttributeKind::MinSize.create_attr(cx.llcx));
            to_add.push(llvm::AttributeKind::OptimizeForSize.create_attr(cx.llcx));
        }
        if let Some(instance) = instance {
            to_add.extend(inline_attr(cx, tcx, instance, codegen_fn_attrs));
        }
    }''')
    reliable = "compiler/rustc_codegen_llvm/src/llvm_util.rs"
    for kind in ["f16", "f128"]:
        edit(reliable, "    cfg.has_reliable_" + kind + " = match (target_arch, target_os) {",
             "    cfg.has_reliable_" + kind + " = match (target_arch, target_os) {\n        (Arch::Other(name), _) if name == \"mc6809\" => false,")
    edit("compiler/rustc_llvm/build.rs", '    "msp430",', '    "msp430",\n    "mc6809",')
    edit("library/core/src/ffi/primitives.rs", '                target_arch = "msp430",',
         '                target_arch = "msp430",\n                target_arch = "mc6809",')
    # The initial target excludes formatting. Keep <=64-bit formatting needed
    # internally by panic code, but do not force unsupported i128 arithmetic
    # into core's eagerly instantiated formatting functions. Unsupported
    # wide formatting traps explicitly, following core's nofloat approach.
    numeric = "library/core/src/fmt/num.rs"
    edit(numeric, 'radix_integers! { i128, u128 }', '#[cfg(not(no_i128_fmt))]\nradix_integers! { i128, u128 }')
    edit(numeric, '''impl_Debug! {
    i8 i16 i32 i64 i128 isize
    u8 u16 u32 u64 u128 usize
}''', '''impl_Debug! {
    i8 i16 i32 i64 isize
    u8 u16 u32 u64 usize
}
#[cfg(not(no_i128_fmt))]
impl_Debug! { i128 u128 }

#[cfg(no_i128_fmt)]
mod unsupported_wide_format {
    use crate::fmt;
    macro_rules! unsupported {
        ($ty:ty, $($trait:ident),*) => {$(
            #[stable(feature = "rust1", since = "1.0.0")]
            impl fmt::$trait for $ty {
                fn fmt(&self, _: &mut fmt::Formatter<'_>) -> fmt::Result {
                    panic!("128-bit formatting is unsupported on this target")
                }
            }
        )*};
    }
    unsupported!(u128, Debug, Display, Binary, Octal, LowerHex, UpperHex, LowerExp, UpperExp);
    unsupported!(i128, Debug, Display, Binary, Octal, LowerHex, UpperHex, LowerExp, UpperExp);
}''')
    for marker in ['impl_Exp!(i128, u128; as u128 into exp_u128);',
                   'impl fmt::Display for u128 {', 'impl fmt::Display for i128 {',
                   'impl u128 {', 'impl i128 {']:
        cfg = 'all(not(no_i128_fmt), not(target_arch="mc6809"))' if marker.startswith('impl fmt::Display') else 'not(no_i128_fmt)'
        edit(numeric, marker, '#[cfg(' + cfg + ')]\n' + marker)
    decimal_name = "library/core/src/fmt/mc6809_decimal128.rs"
    changes[decimal_name] = ("", (ROOT / "runtime/core_decimal128.rs").read_text())
    base, text = changes[numeric]
    text += '\n#[cfg(all(target_arch="mc6809", not(no_i128_fmt)))]\nmod mc6809_decimal128 { include!("mc6809_decimal128.rs"); }\n'
    changes[numeric] = (base, text)
    edit("compiler/rustc_llvm/src/lib.rs", '    init_target!(\n        llvm_component = "msp430",', '''    init_target!(
        llvm_component = "mc6809",
        LLVMInitializeMC6809TargetInfo,
        LLVMInitializeMC6809Target,
        LLVMInitializeMC6809TargetMC,
        LLVMInitializeMC6809AsmPrinter,
        LLVMInitializeMC6809AsmParser
    );
    init_target!(
        llvm_component = "msp430",''')
    edit("compiler/rustc_target/src/callconv/mod.rs", "mod msp430;", "mod msp430;\nmod mc6809;")
    edit("compiler/rustc_target/src/callconv/mod.rs", "            arch @ (Arch::SpirV | Arch::Other(_)) => {", '''            Arch::Other(name) if name == "mc6809" => {
                compute_abi::<mc6809::MC6809CallConv, _, _>(cx, self)
            }
            arch @ (Arch::SpirV | Arch::Other(_)) => {''')
    edit("compiler/rustc_target/src/callconv/mod.rs", '''        match &spec.arch {
            Arch::X86 => x86::compute_rust_abi_info(cx, self),''', '''        if matches!(&spec.arch, Arch::Other(name) if name == "mc6809") {
            // Aggregate values use explicit memory parameters. Do not let the
            // generic Rust ABI split them into unsupported multi-register IR returns.
            compute_abi::<mc6809::MC6809CallConv, _, _>(cx, self);
            return;
        }
        match &spec.arch {
            Arch::X86 => x86::compute_rust_abi_info(cx, self),''')
    asm_symbols = "compiler/rustc_span/src/symbol.rs"
    edit(asm_symbols, "        reg_byte,\n        reg_data,", "        reg_byte,\n        reg_clobber,\n        reg_data,")
    asm_target = "compiler/rustc_target/src/asm/mod.rs"
    edit(asm_target, "mod msp430;", "mod msp430;\nmod mc6809;")
    edit(asm_target, "pub use msp430::{Msp430InlineAsmReg, Msp430InlineAsmRegClass};",
         "pub use msp430::{Msp430InlineAsmReg, Msp430InlineAsmRegClass};\npub use mc6809::{Mc6809InlineAsmReg, Mc6809InlineAsmRegClass};")
    edit(asm_target, "    CSKY,\n}", "    CSKY,\n    Mc6809,\n}")
    edit(asm_target, "    CSKY(CSKYInlineAsmRegClass),\n    // Placeholder for invalid register constraints for the current target",
         "    CSKY(CSKYInlineAsmRegClass),\n    Mc6809(Mc6809InlineAsmRegClass),\n    // Placeholder for invalid register constraints for the current target")
    edit(asm_target, "            Self::CSKY(r) => r.name(),\n            Self::Err => rustc_span::sym::reg,",
         "            Self::CSKY(r) => r.name(),\n            Self::Mc6809(r) => r.name(),\n            Self::Err => rustc_span::sym::reg,")
    edit(asm_target, "            Self::CSKY(r) => r.suggest_class(arch, ty).map(InlineAsmRegClass::CSKY),\n            Self::Err => unreachable!",
         "            Self::CSKY(r) => r.suggest_class(arch, ty).map(InlineAsmRegClass::CSKY),\n            Self::Mc6809(r) => r.suggest_class(arch, ty).map(InlineAsmRegClass::Mc6809),\n            Self::Err => unreachable!")
    edit(asm_target, "            Self::CSKY(r) => r.suggest_modifier(arch, ty),\n            Self::Err => unreachable!",
         "            Self::CSKY(r) => r.suggest_modifier(arch, ty),\n            Self::Mc6809(r) => r.suggest_modifier(arch, ty),\n            Self::Err => unreachable!")
    edit(asm_target, "            Self::CSKY(r) => r.default_modifier(arch),\n            Self::Err => unreachable!",
         "            Self::CSKY(r) => r.default_modifier(arch),\n            Self::Mc6809(r) => r.default_modifier(arch),\n            Self::Err => unreachable!")
    edit(asm_target, "            Self::CSKY(r) => r.supported_types(arch).into(),\n            Self::Err => unreachable!",
         "            Self::CSKY(r) => r.supported_types(arch).into(),\n            Self::Mc6809(r) => r.supported_types(arch).into(),\n            Self::Err => unreachable!")
    edit(asm_target, "            Self::CSKY(r) => r.valid_modifiers(arch),\n            Self::Err => unreachable!",
         "            Self::CSKY(r) => r.valid_modifiers(arch),\n            Self::Mc6809(r) => r.valid_modifiers(arch),\n            Self::Err => unreachable!")
    edit(asm_target, "            Arch::Other(_) => None,", '''            Arch::Other(name) if name == "mc6809" => Some(Self::Mc6809),
            Arch::Other(_) => None,''')
    edit(asm_target, '''            InlineAsmArch::CSKY => Self::CSKY(CSKYInlineAsmReg::parse(name)?),
        })''', '''            InlineAsmArch::CSKY => Self::CSKY(CSKYInlineAsmReg::parse(name)?),
            InlineAsmArch::Mc6809 => Self::Mc6809(Mc6809InlineAsmReg::parse(name)?),
        })''')
    edit(asm_target, '''            InlineAsmArch::CSKY => Self::CSKY(CSKYInlineAsmRegClass::parse(name)?),
        })''', '''            InlineAsmArch::CSKY => Self::CSKY(CSKYInlineAsmRegClass::parse(name)?),
            InlineAsmArch::Mc6809 => Self::Mc6809(Mc6809InlineAsmRegClass::parse(name)?),
        })''')
    edit(asm_target, '''        InlineAsmArch::CSKY => {
            let mut map = csky::regclass_map();
            csky::fill_reg_map(arch, reloc_model, target_features, target, &mut map);
            map
        }
    }''', '''        InlineAsmArch::CSKY => {
            let mut map = csky::regclass_map();
            csky::fill_reg_map(arch, reloc_model, target_features, target, &mut map);
            map
        }
        InlineAsmArch::Mc6809 => {
            let mut map = mc6809::regclass_map();
            mc6809::fill_reg_map(arch, reloc_model, target_features, target, &mut map);
            map
        }
    }''')
    edit(asm_target, "    CSKY(CSKYInlineAsmReg),", "    CSKY(CSKYInlineAsmReg),\n    Mc6809(Mc6809InlineAsmReg),")
    for tail in [
        "r.name().into()",
        "InlineAsmRegClass::CSKY(r.reg_class())",
        "r.validate(arch, reloc_model, target_features, target, is_clobber)",
        "r.emit(out, arch, modifier)",
    ]:
        edit(asm_target, f"            Self::CSKY(r) => {tail},",
             f"            Self::CSKY(r) => {tail},\n            Self::Mc6809(r) => {tail.replace('::CSKY', '::Mc6809')},")
    edit(asm_target, "            Self::CSKY(_) => cb(self),",
         "            Self::CSKY(_) => cb(self),\n            Self::Mc6809(r) => r.overlapping_regs(|r| cb(Self::Mc6809(r))),")
    edit(asm_target, "    Msp430,\n    Xtensa,", "    Msp430,\n    Mc6809,\n    Xtensa,")
    edit(asm_target, '''            InlineAsmArch::Msp430 => match name {
                "C" | "system" => Ok(InlineAsmClobberAbi::Msp430),
                _ => Err(&["C", "system"]),
            },''', '''            InlineAsmArch::Msp430 => match name {
                "C" | "system" => Ok(InlineAsmClobberAbi::Msp430),
                _ => Err(&["C", "system"]),
            },
            InlineAsmArch::Mc6809 => match name {
                "C" | "system" => Ok(InlineAsmClobberAbi::Mc6809),
                _ => Err(&["C", "system"]),
            },''')
    edit(asm_target, "            InlineAsmClobberAbi::Xtensa => clobbered_regs! {",
         '''            InlineAsmClobberAbi::Mc6809 => clobbered_regs! {
                Mc6809 Mc6809InlineAsmReg {
                    // Separate A/B entries retain the other half's clobber
                    // when an explicit output occupies only one byte of D.
                    a, b, x, rs0, rs1, rs2, rs3,
                }
            },
            InlineAsmClobberAbi::Xtensa => clobbered_regs! {''')
    llvm_asm = "compiler/rustc_codegen_llvm/src/asm.rs"
    edit(llvm_asm, '''                InlineAsmArch::M68k => {
                    constraints.push("~{ccr}".to_string());
                }
                InlineAsmArch::CSKY => {''', '''                InlineAsmArch::M68k => {
                    constraints.push("~{ccr}".to_string());
                }
                InlineAsmArch::Mc6809 => {
                    constraints.push("~{cc}".to_string());
                }
                InlineAsmArch::CSKY => {''')
    edit(llvm_asm, '            CSKY(CSKYInlineAsmRegClass::freg) => "f",',
         '            CSKY(CSKYInlineAsmRegClass::freg) => "f",\n            Mc6809(Mc6809InlineAsmRegClass::reg) => "r",\n            Mc6809(Mc6809InlineAsmRegClass::reg_byte) => "q",\n            Mc6809(Mc6809InlineAsmRegClass::reg_data) => "d",\n            Mc6809(Mc6809InlineAsmRegClass::reg_addr) => "a",\n            Mc6809(Mc6809InlineAsmRegClass::reg_clobber) => unreachable!("clobber-only"),')
    edit(llvm_asm, '        CSKY(_) => None,', '        CSKY(_) => None,\n        Mc6809(_) => None,')
    edit(llvm_asm, '        CSKY(CSKYInlineAsmRegClass::freg) => cx.type_f32(),',
         '        CSKY(CSKYInlineAsmRegClass::freg) => cx.type_f32(),\n        Mc6809(Mc6809InlineAsmRegClass::reg | Mc6809InlineAsmRegClass::reg_data | Mc6809InlineAsmRegClass::reg_addr) => cx.type_i16(),\n        Mc6809(Mc6809InlineAsmRegClass::reg_byte) => cx.type_i8(),\n        Mc6809(Mc6809InlineAsmRegClass::reg_clobber) => unreachable!("clobber-only"),')
    mc6809_asm = "compiler/rustc_target/src/asm/mc6809.rs"
    mc6809_asm_text = (ROOT / "runtime/mc6809_inline_asm.rs").read_text()
    changes[mc6809_asm] = ("", mc6809_asm_text)

    # This fork is an earlier LLVM 24 snapshot than rustc's LLVM-24 API
    # conditionals expect. Keep the working legacy emission interface; do not
    # remove optimizations or replace any target operation.
    wrapper = "compiler/rustc_llvm/llvm-wrapper/PassWrapper.cpp"
    edit(wrapper, '''#if LLVM_VERSION_LT(24, 0)
static codegen::RegisterCodeGenFlags CGF;
#endif''', 'static codegen::RegisterCodeGenFlags CGF; // pinned LLVM-MC6809 API')
    edit(wrapper, '''#if LLVM_VERSION_LT(24, 0)
  TargetOptions Options = codegen::InitTargetOptionsFromCodeGenFlags(Trip);
  Options.FloatABIType = FloatABIType;
#else
  TargetOptions Options =
      codegen::getTargetOptions(cl::getCAPILibraryOptions(), Trip);
#endif''', '''  TargetOptions Options = codegen::InitTargetOptionsFromCodeGenFlags(Trip);
''')
    edit(wrapper, '''#if LLVM_VERSION_GE(24, 0)
  for (const cl::LibraryOptions *L : codegen::getToolOptions())''', '''#if 0 // pinned LLVM-MC6809 uses RegisterCodeGenFlags
  for (const cl::LibraryOptions *L : codegen::getToolOptions())''')
    edit(wrapper, '''#if LLVM_VERSION_GE(24, 0)
    if (plugin.PreCodeGenCallback''', '''#if 0 // pinned LLVM-MC6809 plugin callback ABI
    if (plugin.PreCodeGenCallback''')
    edit(wrapper, '''#if LLVM_VERSION_GE(24, 0)
  Error CodeGenError =''', '''#if 0 // pinned LLVM-MC6809 supports legacy addPassesToEmitFile
  Error CodeGenError =''')
    edit(wrapper, '''  PM->add(new RuntimeLibraryInfoWrapper(
      TargetTriple, Options->ExceptionModel, Options->FloatABIType,
      Options->EABIVersion, Options->MCOptions.ABIName, Options->VecLib));''',
         '''  PM->add(new RuntimeLibraryInfoWrapper(Options->MCOptions.ABIName,
                                            Options->VecLib));''')
    # These arguments belong to the newer command-line library-options API.
    for marker in ["computeDeadSymbolsWithConstProp(", "ComputeCrossModuleImport(", "thinLTOResolvePrevailingInIndex("]:
        edit(wrapper, marker + '''
#if LLVM_VERSION_GE(24, 0)
      cl::getCAPILibraryOptions(),
#endif''', marker + "\n// pinned LLVM-MC6809: no LibraryOptions parameter")
    new_name = "compiler/rustc_target/src/callconv/mc6809.rs"
    new_text = '''// MC6809 LLVM C calling convention, using Clang's DefaultABIInfo.
// Scalars retain their LLVM type; sub-int integers carry extension attributes.
// Aggregates are passed indirectly. LLVM implements physical register placement.
use rustc_abi::{CanonAbi, TyAbiInterface};
use crate::callconv::{ArgAbi, ComputeCallConv};

pub(crate) struct MC6809CallConv { c_abi: bool }

fn classify<Ty>(arg: &mut ArgAbi<'_, Ty>) {
    if arg.is_ignore() { return; }
    if arg.layout.is_aggregate() {
        arg.make_indirect();
    } else {
        arg.extend_integer_width_to(16);
    }
}

impl<'a, Ty, C> ComputeCallConv<'a, Ty, C> for MC6809CallConv
where Ty: TyAbiInterface<'a, C> + Copy,
{
    fn new(_cx: &C, conv: CanonAbi, _c_variadic: bool) -> Self {
        Self { c_abi: matches!(conv, CanonAbi::C) }
    }
    fn passes_zsts(&self) -> bool { false }
    fn compute_ret_abi(&mut self, _cx: &C, ret: &mut ArgAbi<'a, Ty>) { classify(ret); }
    fn compute_arg_abi(&mut self, cx: &C, arg: &mut ArgAbi<'a, Ty>, _vararg: bool) {
        if arg.layout.pass_indirectly_in_non_rustic_abis(cx) {
            arg.make_indirect();
        } else if !arg.is_ignore() && arg.layout.is_aggregate() && self.c_abi {
            arg.pass_by_stack_offset(None);
        } else {
            classify(arg);
        }
    }
}
'''
    path = SOURCE / new_name
    changes[new_name] = ("", new_text)
    for name, (before, after) in changes.items():
        path = SOURCE / name
        if not path.exists() or path.read_text() != after:
            path.write_text(after)
    names = ["compiler/rustc_llvm/build.rs", "compiler/rustc_llvm/src/lib.rs",
             "compiler/rustc_target/src/callconv/mod.rs", asm_target, llvm_asm, mc6809_asm, asm_symbols,
             "library/core/src/ffi/primitives.rs",
             "library/core/src/fmt/num.rs", decimal_name, new_name, wrapper, reliable, *compact_files]
    patch = []
    with tarfile.open(ROOT / ".tools/rust.tar.gz") as archive:
        prefix = archive.getnames()[0].split('/')[0]
        for name in names:
            try:
                before = archive.extractfile(prefix + '/' + name).read().decode()
            except KeyError:
                before = ""
            after = (SOURCE / name).read_text()
            patch.extend(difflib.unified_diff(before.splitlines(True), after.splitlines(True),
                         fromfile="a/" + name if before else "/dev/null", tofile="b/" + name))
    (ROOT / "patches/rustc-mc6809.patch").write_text("".join(patch))


if __name__ == "__main__":
    main()
