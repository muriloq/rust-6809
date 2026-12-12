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
                     "library/core/src/ffi/primitives.rs",
                     "library/core/src/fmt/num.rs",
                     "compiler/rustc_llvm/llvm-wrapper/PassWrapper.cpp"]:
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
        edit(numeric, marker, '#[cfg(not(no_i128_fmt))]\n' + marker)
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
             "compiler/rustc_target/src/callconv/mod.rs", "library/core/src/ffi/primitives.rs",
             "library/core/src/fmt/num.rs", new_name, wrapper]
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
