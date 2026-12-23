#!/usr/bin/env python3
"""Narrow LLVM-MC6809 fixes demonstrated by Rust core and permanent probes."""
from pathlib import Path
import difflib
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
NAME = "llvm/lib/Target/MC6809/GISel/MC6809LegalizerInfo.cpp"


def append_superoptimizer_patch(patch):
    source = ROOT / "patches/llvm-mc6809-superopt.patch"
    apply = ["git", "apply", "--directory=.sources/llvm"]
    # The generator may have regenerated one source while other files already
    # contain the static patch. Apply/check each file separately so that this
    # mixed state remains idempotent without reversing unrelated source edits.
    for fragment in re.split(r"(?m)(?=^--- )", source.read_text()):
        if not fragment.strip():
            continue
        data = fragment.encode()
        reverse = subprocess.run([*apply, "--check", "--reverse", "-"],
                                 cwd=ROOT, input=data, capture_output=True)
        if reverse.returncode:
            subprocess.run([*apply, "-"], cwd=ROOT, input=data, check=True)
    patch.append(source.read_text())


def main():
    path = ROOT / ".sources/llvm" / NAME
    original = ROOT / ".tools/MC6809LegalizerInfo.original.cpp"
    if not original.exists():
        original.write_bytes(path.read_bytes())
    before = original.read_text()
    old = "getActionDefinitionsBuilder({G_AND, G_OR, G_XOR}).legalFor({S8, S16}).customFor({S1, S32}).clampScalar(0, S8, S16);"
    new = """// Rust/LLVM optimizations produce non-power-of-two integers (e.g. i15).
  // Bitwise operations widen without changing the observable low bits.
  auto &Bitwise = getActionDefinitionsBuilder({G_AND, G_OR, G_XOR})
      .legalFor({S8}).customFor({S1, S32});
  if (IsHD6309)
    Bitwise.legalFor({S16});
  else
    Bitwise.customFor({S16}); // no native word register-register logical op
  Bitwise.widenScalarToNextPow2(0, /*Min=*/8).clampScalar(0, S8, S16);"""
    if before.count(old) != 1:
        raise RuntimeError("unexpected pinned LLVM legalizer source")
    after = before.replace(old, new)
    after = after.replace('  assert(Ty == LLT::scalar(32) && "Expected s1 or s32");',
                          '''  if (Ty == LLT::scalar(16))
    return Helper.narrowScalar(MI, 0, LLT::scalar(8)) != LegalizerHelper::UnableToLegalize;
  assert(Ty == LLT::scalar(32) && "Expected s1, s16 or s32");''')
    after = after.replace('getActionDefinitionsBuilder(G_UMULH).legalFor({S8}).lowerFor({S16, S32}).minScalar(0, S8);',
                          'getActionDefinitionsBuilder(G_UMULH).legalFor({S8}).lowerFor({S16, S32}).customFor({S64}).minScalar(0, S8);')
    after = after.replace('getActionDefinitionsBuilder(G_SMULH).lowerFor({S8, S16, S32}).minScalar(0, S8);',
                          'getActionDefinitionsBuilder(G_SMULH).lowerFor({S8, S16, S32}).customFor({S64}).minScalar(0, S8);')
    after = after.replace('  case G_FMINIMUM:\n  case G_FMAXIMUM: {', '''  case G_UMULH:
  case G_SMULH: {
    auto &Ctx = MI.getMF()->getFunction().getContext();
    Type *Ty = Type::getInt64Ty(Ctx);
    const char *Name = MI.getOpcode() == G_UMULH
        ? "__rust6809_umulh64" : "__rust6809_smulh64";
    if (!Helper.createLibcall(Name, {MI.getOperand(0).getReg(), Ty, 0},
          {{MI.getOperand(1).getReg(), Ty, 0},
           {MI.getOperand(2).getReg(), Ty, 1}}, CallingConv::C, LocObserver))
      return false;
    MI.eraseFromParent();
    return true;
  }
  case G_FMINIMUM:
  case G_FMAXIMUM: {''')
    old_cmp = 'getActionDefinitionsBuilder(G_ICMP)'
    # Insert the widening before the final clamp, after the legal/custom rules.
    start = after.index(old_cmp)
    end = after.index(';', start)
    comparison = after[start:end + 1]
    updated = comparison.replace('.clampScalar(1, S8, S16)',
                                 '.widenScalarToNextPow2(1, /*Min=*/8).clampScalar(1, S8, S16)')
    if comparison == updated:
        raise RuntimeError('unexpected pinned comparison legalizer')
    after = after[:start] + updated + after[end + 1:]
    for old_rule, new_rule in [
        ('getActionDefinitionsBuilder(G_IMPLICIT_DEF).legalFor(LegalTypesWithOne).legalFor({S32, S64});',
         'getActionDefinitionsBuilder(G_IMPLICIT_DEF).legalFor(LegalTypesWithOne).legalFor({S32, S64}).widenScalarToNextPow2(0, /*Min=*/8);'),
        ('getActionDefinitionsBuilder({G_FREEZE, G_CONSTANT}).legalFor(LegalTypesWithOne).clampScalar(0, S8, S16);',
         'getActionDefinitionsBuilder({G_FREEZE, G_CONSTANT}).legalFor(LegalTypesWithOne).widenScalarToNextPow2(0, /*Min=*/8).clampScalar(0, S8, S16);'),
        ('getActionDefinitionsBuilder(G_PHI).legalFor({P, S1, S8, S16, S32}).clampScalar(0, S8, S32);',
         'getActionDefinitionsBuilder(G_PHI).legalFor({P, S1, S8, S16, S32}).widenScalarToNextPow2(0, /*Min=*/8).clampScalar(0, S8, S32);'),
        ('getActionDefinitionsBuilder(G_PHI).legalFor({P, S1, S8, S16}).clampScalar(0, S8, S16);',
         'getActionDefinitionsBuilder(G_PHI).legalFor({P, S1, S8, S16}).widenScalarToNextPow2(0, /*Min=*/8).clampScalar(0, S8, S16);'),
    ]:
        if after.count(old_rule) != 1:
            raise RuntimeError('unexpected pinned scalar legalization rule')
        after = after.replace(old_rule, new_rule)
    # Rust float casts saturate (including NaN to zero). LLVM's generic
    # expansion uses ordered comparisons/selects and the existing conversions.
    after = after.replace('  getActionDefinitionsBuilder({G_FPTOSI, G_FPTOUI})',
                          '  getActionDefinitionsBuilder({G_FPTOSI_SAT, G_FPTOUI_SAT}).lower();\n  getActionDefinitionsBuilder({G_FPTOSI, G_FPTOUI})')
    # The pinned load/store custom gate also catches truncating i32 stores.
    # Preserve the big-endian address/MMO and explicitly truncate the value.
    after = after.replace('  case G_LOAD:\n', '  case G_STORE: {\n    auto Value = Helper.MIRBuilder.buildTrunc((*MI.memoperands_begin())->getMemoryType(), MI.getOperand(0).getReg());\n    LocObserver.changingInstr(MI);\n    MI.getOperand(0).setReg(Value.getReg(0));\n    LocObserver.changedInstr(MI);\n    return true;\n  }\n  case G_LOAD:\n', 1)
    # Generic lowerLoad does not support big-endian i24/i40/etc. Split
    # byte-sized, non-power-of-two accesses using its endian-aware reducer.
    after = after.replace('  getActionDefinitionsBuilder({G_LOAD, G_STORE})\n', '  getActionDefinitionsBuilder({G_LOAD, G_STORE})\n      .narrowScalarIf([](const LegalityQuery &Q) {\n        if (!Q.Types[0].isScalar() || Q.MMODescrs.empty()) return false;\n        auto Bits = Q.Types[0].getSizeInBits();\n        return Bits == Q.MMODescrs[0].MemoryTy.getSizeInBits() &&\n            Bits % 8 == 0 && !isPowerOf2_64(Bits);\n      }, LegalizeMutations::changeTo(0, S8))\n')
    after = after.replace('return TypeSize == 32 && MemSize == 16;',
                          'return (TypeSize == 32 && MemSize == 16) || (TypeSize == 16 && MemSize == 8);')
    old_shift = "      .customForCartesianProduct({S32}, {S8})\n      // A shift amount of an odd width"
    new_shift = "      .customForCartesianProduct({S32}, {S8})\n      // LLVM lowers small enum switches to an i4 variable shift.\n      .customForCartesianProduct(LegalScalars, {LLT::scalar(4)})\n      // A shift amount of an odd width"
    if after.count(old_shift) != 1:
        raise RuntimeError('unexpected pinned shift legalizer rule')
    after = after.replace(old_shift, new_shift)
    old_amount = "  // A rotate amount is taken modulo the width, so a wide amount (an i16\n"
    new_amount = "  // LLVM-generated enum switch tables can use a four-bit shift count.\n  // Widen narrow unsigned counts to a byte without changing their value.\n  if (!IsRotate && MRI.getType(AmtReg) != S8 &&\n      MRI.getType(AmtReg).getSizeInBits() < 8) {\n    Helper.Observer.changingInstr(MI);\n    AmtReg = Builder.buildZExt(S8, AmtReg).getReg(0);\n    MI.getOperand(2).setReg(AmtReg);\n    Helper.Observer.changedInstr(MI);\n  }\n\n  // A rotate amount is taken modulo the width, so a wide amount (an i16\n"
    if after.count(old_amount) != 1:
        raise RuntimeError('unexpected shift amount legalization site')
    after = after.replace(old_amount, new_amount)
    from f128_llvm import legalizer
    after = legalizer(after)
    from int128_llvm import legalizer as integer_legalizer
    after = integer_legalizer(after)
    # Single-thread fences order accesses against interrupt handlers. Keep a
    # machine barrier through scheduling, even though the CPU needs no opcode.
    after = after.replace('  getActionDefinitionsBuilder(G_BR).alwaysLegal();',
                          '  getActionDefinitionsBuilder(G_FENCE).alwaysLegal();\n  getActionDefinitionsBuilder(G_BR).alwaysLegal();')
    if path.read_text() != after:
        path.write_text(after)
    patch = list(difflib.unified_diff(before.splitlines(True), after.splitlines(True),
                                    fromfile="a/" + NAME, tofile="b/" + NAME))
    selector_name = "llvm/lib/Target/MC6809/GISel/MC6809InstructionSelector.cpp"
    selector = ROOT / ".sources/llvm" / selector_name
    original_selector = ROOT / ".tools/MC6809InstructionSelector.original.cpp"
    if not original_selector.exists():
        original_selector.write_bytes(selector.read_bytes())
    before_selector = original_selector.read_text()
    marker = '    // Ensure that target-independent pseudos like COPY have register classes.'
    capture = '''    // A returned/passed i1 can go directly to a physical-byte COPY,
    // without a G_ZEXT. Capture its flag at the producer, not here after
    // intervening instructions may have clobbered CC.
    if (MI.getOpcode() == TargetOpcode::COPY &&
        MI.getOperand(1).isReg() && MI.getOperand(1).getReg().isVirtual()) {
      Register Src = MI.getOperand(1).getReg();
      Register Dst = MI.getOperand(0).getReg();
      const TargetRegisterClass *DstRC = Dst.isVirtual()
          ? MRI->getRegClassOrNull(Dst) : nullptr;
      if (MRI->getType(Src) == LLT::scalar(1) &&
          (!Dst.isVirtual() || (DstRC && DstRC != &MC6809::PHANTOM_CARRYRegClass)))
        if (auto Flag = getPhantomCarryFlag(Src, *MRI, &CarryFlagOf))
          MI.getOperand(1).setReg(bindFlagToByte(Src, *Flag));
    }
'''
    if before_selector.count(marker) != 1:
        raise RuntimeError('unexpected pinned instruction selector')
    after_selector = before_selector.replace(marker, capture + marker)
    fence_marker = '  // isPreISelOpcode is stolen from llvm-mos.'
    after_selector = after_selector.replace(fence_marker, '''  if (MI.getOpcode() == TargetOpcode::G_FENCE) {
    // The 6809 has no hardware memory reordering. Keep system and
    // single-thread fences as compiler scheduling barriers; atomic memory
    // accesses themselves are serialized by the DECB runtime helpers.
    if (MI.getOperand(1).getImm() != SyncScope::SingleThread &&
        MI.getOperand(1).getImm() != SyncScope::System)
      report_fatal_error("MC6809 supports only system and singlethread compiler fences");
    BuildMI(*MBB, MI, MI.getDebugLoc(), TII.get(TargetOpcode::MEMBARRIER));
    MI.eraseFromParent();
    return true;
  }

''' + fence_marker)
    phi_marker = '  // isPreISelOpcode is stolen from llvm-mos.'
    phi_capture = '''  // PHI elimination later inserts real copies for each incoming value.
  // A flag must therefore be captured as a byte at its producer before a
  // PHI can merge it with constants/other flags across basic blocks.
  if (MI.getOpcode() == TargetOpcode::G_PHI || MI.getOpcode() == TargetOpcode::PHI) {
    for (unsigned I = 1; I + 1 < MI.getNumOperands(); I += 2) {
      Register Src = MI.getOperand(I).getReg();
      if (Src.isVirtual() && MRI->getType(Src) == LLT::scalar(1))
        if (auto Flag = getPhantomCarryFlag(Src, *MRI, &CarryFlagOf))
          MI.getOperand(I).setReg(bindFlagToByte(Src, *Flag));
    }
  }

'''
    if after_selector.count(phi_marker) != 1:
        raise RuntimeError('unexpected pinned PHI selector')
    after_selector = after_selector.replace(phi_marker, phi_capture + phi_marker)
    after_selector = after_selector.replace(
        '  if (MI.getOpcode() == TargetOpcode::G_PTR_ADD && tryFusePostModify(MI))',
        '  const bool SingleIndex = MF->getTarget().getTargetTriple().isOSOS9() &&\n      TRI.hasStackRealignment(*MF);\n  if (!SingleIndex && MI.getOpcode() == TargetOpcode::G_PTR_ADD && tryFusePostModify(MI))')
    after_selector = after_selector.replace(
        '  if ((MI.getOpcode() == TargetOpcode::G_LOAD || MI.getOpcode() == TargetOpcode::G_STORE) && tryFusePostIncAtAccess(MI))',
        '  if (!SingleIndex && (MI.getOpcode() == TargetOpcode::G_LOAD || MI.getOpcode() == TargetOpcode::G_STORE) && tryFusePostIncAtAccess(MI))')
    if selector.read_text() != after_selector:
        selector.write_text(after_selector)
    patch += list(difflib.unified_diff(before_selector.splitlines(True), after_selector.splitlines(True),
                                     fromfile="a/" + selector_name, tofile="b/" + selector_name))
    # OS-9 reserves U, and a realigned frame also reserves Y. A pointer
    # store must not require two independent INDEX16 registers in that frame.
    copies_suffix = r'''

namespace {
class MC6809SingleIndexStores : public MachineFunctionPass {
public:
  static char ID;
  MC6809SingleIndexStores() : MachineFunctionPass(ID) {}
  StringRef getPassName() const override { return "MC6809 single-index stores"; }
  bool runOnMachineFunction(MachineFunction &MF) override {
    if (!MF.getTarget().getTargetTriple().isOSOS9() ||
        !MF.getSubtarget().getRegisterInfo()->hasStackRealignment(MF))
      return false;
    MachineRegisterInfo &MRI = MF.getRegInfo();
    const TargetInstrInfo &TII = *MF.getSubtarget().getInstrInfo();
    bool Changed = false;
    SmallVector<MachineInstr *, 8> Calls;
    for (MachineBasicBlock &MBB : MF)
      for (MachineInstr &MI : MBB)
        if (MI.getOpcode() == MC6809::JSRi_o0)
          Calls.push_back(&MI);
    for (MachineInstr *Call : Calls) {
      Register Target = Call->getOperand(0).getReg();
      if (!Target.isVirtual())
        continue;
      MachineInstr *Def = MRI.getVRegDef(Target);
      if (!Def)
        continue;
      // X may carry the first argument at the call. Save the target at
      // its definition, BEFORE argument copies occupy X, then use the
      // 6809's indirect-through-stack JSR addressing mode.
      int FI = MF.getFrameInfo().CreateStackObject(2, Align(1), false);
      auto At = Def->isPHI() ? Def->getParent()->getFirstNonPHI()
                            : std::next(Def->getIterator());
      BuildMI(*Def->getParent(), At, Def->getDebugLoc(), TII.get(MC6809::Store_iPtr_Mem))
          .addReg(Target).addFrameIndex(FI).addImm(0);
      MachineInstrBuilder NewCall = BuildMI(*Call->getParent(), *Call,
          Call->getDebugLoc(), TII.get(MC6809::JSR_iPtr_Mem));
      NewCall.addFrameIndex(FI).addImm(0);
      for (unsigned I = 1; I < Call->getNumOperands(); ++I)
        NewCall.add(Call->getOperand(I));
      Call->eraseFromParent();
      Changed = true;
    }
    for (MachineBasicBlock &MBB : MF)
      for (MachineInstr &MI : llvm::make_early_inc_range(MBB)) {
        // A two-address LEA otherwise creates an INDEX-to-INDEX copy
        // whose source must remain live. Compute the offset in the word
        // bank, so its source index can be spilled before the final COPY.
        if (MI.getOpcode() == MC6809::LEAPtrAdd_Imm) {
          Register Input = MRI.createVirtualRegister(&MC6809::ACC16RegClass);
          Register Output = MRI.createVirtualRegister(&MC6809::ACC16RegClass);
          BuildMI(MBB, MI, MI.getDebugLoc(), TII.get(TargetOpcode::COPY), Input)
              .addReg(MI.getOperand(1).getReg());
          BuildMI(MBB, MI, MI.getDebugLoc(), TII.get(MC6809::Add_i16_ImmKeepCC), Output)
              .addReg(Input).add(MI.getOperand(2));
          BuildMI(MBB, MI, MI.getDebugLoc(), TII.get(TargetOpcode::COPY),
                  MI.getOperand(0).getReg()).addReg(Output);
          MI.eraseFromParent();
          Changed = true;
          continue;
        }
        // A folded pointer compare against [X] still needs an index for
        // the compared value as well as its memory address. In a realigned
        // OS-9 frame those cannot both occupy the sole free index X. Keep
        // the address indexed and compare the same 16-bit value through
        // D/the word bank, preserving the predicate and memory operands.
        // O0 can retain the loaded pointer as a second register operand.
        // Two INDEX16 inputs are equally impossible here, even when spilling
        // cannot fold either input. Word-bank copies permit independent spills.
        unsigned RegCompareOpc = 0, RegValue = 0;
        switch (MI.getOpcode()) {
        case MC6809::CompareBranch_ptr_Reg:
          RegCompareOpc = MC6809::CompareBranch_i16_Reg; RegValue = 1; break;
        case MC6809::Compare_ptr_Reg:
          RegCompareOpc = MC6809::Compare_i16_Reg; RegValue = 2; break;
        default: break;
        }
        if (RegCompareOpc) {
          for (unsigned I = RegValue; I != RegValue + 2; ++I) {
            Register Value = MRI.createVirtualRegister(&MC6809::ACC16RegClass);
            BuildMI(MBB, MI, MI.getDebugLoc(), TII.get(TargetOpcode::COPY), Value)
                .addReg(MI.getOperand(I).getReg());
            MI.getOperand(I).setReg(Value);
          }
          MI.setDesc(TII.get(RegCompareOpc));
          Changed = true;
          continue;
        }
        unsigned CompareOpc = 0, CompareValue = 0, CompareAddress = 0;
        switch (MI.getOpcode()) {
        case MC6809::CompareBranch_ptr_Mem:
          CompareOpc = MC6809::CompareBranch_i16_Mem;
          CompareValue = 1; CompareAddress = 2; break;
        case MC6809::Compare_ptr_Mem:
          CompareOpc = MC6809::Compare_i16_Mem;
          CompareValue = 2; CompareAddress = 3; break;
        default: break;
        }
        if (CompareOpc && MI.getOperand(CompareAddress).isReg()) {
          Register Value = MRI.createVirtualRegister(&MC6809::ACC16RegClass);
          BuildMI(MBB, MI, MI.getDebugLoc(), TII.get(TargetOpcode::COPY), Value)
              .addReg(MI.getOperand(CompareValue).getReg());
          MI.getOperand(CompareValue).setReg(Value);
          MI.setDesc(TII.get(CompareOpc));
          Changed = true;
          continue;
        }
        unsigned Opc = 0, ValueOp = 0;
        switch (MI.getOpcode()) {
        case MC6809::Store_iPtr_Mem: Opc = MC6809::Store_i16_Mem; break;
        case MC6809::Store_iPtr_MemIndirect: Opc = MC6809::Store_i16_MemIndirect; break;
        default: continue;
        }
        // Keep the address in X and transfer the stored word to D/RS.
        // This runs after index-bank promotion so it cannot be undone by
        // the bank-crossing optimization. No pointer bits are changed.
        Register Value = MRI.createVirtualRegister(&MC6809::ACC16RegClass);
        BuildMI(MBB, MI, MI.getDebugLoc(), TII.get(TargetOpcode::COPY), Value)
            .addReg(MI.getOperand(ValueOp).getReg());
        MI.getOperand(ValueOp).setReg(Value);
        MI.setDesc(TII.get(Opc));
        Changed = true;
      }
    return Changed;
  }
};
char MC6809SingleIndexStores::ID = 0;
}

MachineFunctionPass *llvm::createMC6809SingleIndexStoresPass() {
  return new MC6809SingleIndexStores;
}
'''
    for name, transform in [
        ("MC6809InsertCopies.cpp", lambda text: text.replace('#include "llvm/CodeGen/MachineFunction.h"', '#include "llvm/CodeGen/MachineFunction.h"\n#include "llvm/CodeGen/MachineFrameInfo.h"\n#include "llvm/Target/TargetMachine.h"') + copies_suffix),
        ("MC6809InsertCopies.h", lambda text: text.replace('MachineFunctionPass *createMC6809InsertCopiesPass();', 'MachineFunctionPass *createMC6809InsertCopiesPass();\nMachineFunctionPass *createMC6809SingleIndexStoresPass();')),
        ("MC6809TargetMachine.cpp", lambda text: text.replace(
            '  void addMachineSSAOptimization() override;',
            '  void addMachineSSAOptimization() override;\n  void addPreRegAlloc() override;').replace(
            'void MC6809PassConfig::addOptimizedRegAlloc() {',
            'void MC6809PassConfig::addPreRegAlloc() {\n  addPass(createMC6809SingleIndexStoresPass());\n}\n\nvoid MC6809PassConfig::addOptimizedRegAlloc() {').replace(
            '#include "llvm/CodeGen/CodeGenTargetMachineImpl.h"',
            '#include "llvm/CodeGen/CodeGenTargetMachineImpl.h"\n#include "llvm/CodeGen/AtomicExpand.h"').replace(
            '  TargetPassConfig::addIRPasses();',
            '  // MC6809 has no atomic instructions. Expand core atomics to the\n'
            '  // target runtime ABI before IR translation.\n'
            '  addPass(createAtomicExpandLegacyPass());\n'
            '  TargetPassConfig::addIRPasses();')),
        ("MC6809Subtarget.cpp", lambda text: text.replace(
            '  Info.setLibcallImpl(RTLIB::SQRT_F64, RTLIB::impl___sqrtdf2);',
            '  Info.setLibcallImpl(RTLIB::SQRT_F64, RTLIB::impl___sqrtdf2);\n'
            '  // The DECB/ROM runtime masks IRQ and FIRQ around operations. OS-9\n'
            '  // deliberately keeps core atomics unavailable; its process-local\n'
            '  // signal provider has an explicit initialization contract.\n'
            '  if (!isOS9()) {\n'
            '    Info.setLibcallImpl(RTLIB::ATOMIC_LOAD_1, RTLIB::impl___atomic_load_1);\n'
            '    Info.setLibcallImpl(RTLIB::ATOMIC_STORE_1, RTLIB::impl___atomic_store_1);\n'
            '    Info.setLibcallImpl(RTLIB::ATOMIC_EXCHANGE_1, RTLIB::impl___atomic_exchange_1);\n'
            '    Info.setLibcallImpl(RTLIB::ATOMIC_COMPARE_EXCHANGE_1, RTLIB::impl___atomic_compare_exchange_1);\n'
            '    Info.setLibcallImpl(RTLIB::ATOMIC_FETCH_ADD_1, RTLIB::impl___atomic_fetch_add_1);\n'
            '    Info.setLibcallImpl(RTLIB::ATOMIC_FETCH_SUB_1, RTLIB::impl___atomic_fetch_sub_1);\n'
            '    Info.setLibcallImpl(RTLIB::ATOMIC_FETCH_AND_1, RTLIB::impl___atomic_fetch_and_1);\n'
            '    Info.setLibcallImpl(RTLIB::ATOMIC_FETCH_OR_1, RTLIB::impl___atomic_fetch_or_1);\n'
            '    Info.setLibcallImpl(RTLIB::ATOMIC_FETCH_XOR_1, RTLIB::impl___atomic_fetch_xor_1);\n'
            '    Info.setLibcallImpl(RTLIB::ATOMIC_FETCH_NAND_1, RTLIB::impl___atomic_fetch_nand_1);\n'
            '    Info.setLibcallImpl(RTLIB::ATOMIC_LOAD_2, RTLIB::impl___atomic_load_2);\n'
            '    Info.setLibcallImpl(RTLIB::ATOMIC_STORE_2, RTLIB::impl___atomic_store_2);\n'
            '    Info.setLibcallImpl(RTLIB::ATOMIC_EXCHANGE_2, RTLIB::impl___atomic_exchange_2);\n'
            '    Info.setLibcallImpl(RTLIB::ATOMIC_COMPARE_EXCHANGE_2, RTLIB::impl___atomic_compare_exchange_2);\n'
            '    Info.setLibcallImpl(RTLIB::ATOMIC_FETCH_ADD_2, RTLIB::impl___atomic_fetch_add_2);\n'
            '    Info.setLibcallImpl(RTLIB::ATOMIC_FETCH_SUB_2, RTLIB::impl___atomic_fetch_sub_2);\n'
            '    Info.setLibcallImpl(RTLIB::ATOMIC_FETCH_AND_2, RTLIB::impl___atomic_fetch_and_2);\n'
            '    Info.setLibcallImpl(RTLIB::ATOMIC_FETCH_OR_2, RTLIB::impl___atomic_fetch_or_2);\n'
            '    Info.setLibcallImpl(RTLIB::ATOMIC_FETCH_XOR_2, RTLIB::impl___atomic_fetch_xor_2);\n'
            '    Info.setLibcallImpl(RTLIB::ATOMIC_FETCH_NAND_2, RTLIB::impl___atomic_fetch_nand_2);\n'
            '  }')),
    ]:
        relative = "llvm/lib/Target/MC6809/" + name
        file = ROOT / ".sources/llvm" / relative
        original = ROOT / ".tools" / (name + ".original")
        if not original.exists():
            original.write_bytes(file.read_bytes())
        before = original.read_text()
        after = transform(before)
        if name == "MC6809TargetMachine.cpp":
            from os9_llvm import target_machine
            after = target_machine(after)
        if file.read_text() != after:
            file.write_text(after)
        patch += list(difflib.unified_diff(before.splitlines(True), after.splitlines(True),
                                         fromfile="a/" + relative, tofile="b/" + relative))
    for name, transform in [
        ("MC6809InstrLogical.td", lambda text: text.replace('def LEAPtrAdd_Imm :', 'def Add_i16_ImmKeepCC : MC6809PtrAdd<ACC16, (ins i16imm:$offset)>;\n\ndef LEAPtrAdd_Imm :')),
        ("MC6809InstrInfo.cpp", lambda text: text.replace('  case MC6809::Add_i8_Imm:\n  case MC6809::Add_i16_Imm:\n    expandImm(AddImm, Builder, MI);',
            '  case MC6809::Add_i16_ImmKeepCC: {\n'
            '    // Pointer arithmetic must preserve the original LEA flag contract.\n'
            '    // Expand after RA so no spill can be scheduled inside this pair.\n'
            '    MachineBasicBlock &MBB = *MI.getParent();\n'
            '    BuildMI(MBB, MI, MI.getDebugLoc(), get(MC6809::PSHSs))\n'
            '        .addReg(MC6809::CC, RegState::Undef);\n'
            '    BuildMI(MBB, std::next(MI.getIterator()), MI.getDebugLoc(), get(MC6809::PULSs))\n'
            '        .addDef(MC6809::CC);\n'
            '    MI.setDesc(get(MC6809::Add_i16_Imm));\n'
            '    addMissingImplicitOperands(MI);\n'
            '    expandImm(AddImm, Builder, MI);\n'
            '    break;\n'
            '  }\n'
            '  case MC6809::Add_i8_Imm:\n  case MC6809::Add_i16_Imm:\n    expandImm(AddImm, Builder, MI);')),
    ]:
        relative = "llvm/lib/Target/MC6809/" + name
        file = ROOT / ".sources/llvm" / relative
        original = ROOT / ".tools" / (name + ".original")
        if not original.exists():
            original.write_bytes(file.read_bytes())
        before = original.read_text()
        after = transform(before)
        if name == "MC6809InstrInfo.cpp":
            from os9_llvm import instruction_info
            after = instruction_info(after)
        if after == before:
            raise RuntimeError("unexpected pinned flag-preserving add source")
        if file.read_text() != after:
            file.write_text(after)
        patch += list(difflib.unified_diff(before.splitlines(True), after.splitlines(True),
                                         fromfile="a/" + relative, tofile="b/" + relative))
    for name, transform in [
        ("MC6809FrameLowering.h", lambda text: text.replace(
            '  bool hasFP(const MachineFunction &MF) const;',
            '''  bool hasFP(const MachineFunction &MF) const;
  // Realigned locals use S, so outgoing argument pushes must remain visible
  // until frame-index elimination can account for their temporary SP delta.
  bool canSimplifyCallFramePseudos(const MachineFunction &MF) const override {
    return !realignsStack(MF) &&
           TargetFrameLowering::canSimplifyCallFramePseudos(MF);
  }''')),
        ("MC6809RegisterInfo.cpp", lambda text: text.replace(
            '  assert(SPAdj == 0 && "Unexpected non-zero SPAdj");',
            '  // Realigned frames retain outgoing-call pseudos and nonzero SPAdj.').replace(
            '  // Fold imm into offset\n  Offset += MI.getOperand(FIOperandNum + 1).getImm();',
            '''  // Locals in a realigned frame are relative to the current S. An
  // outgoing call may temporarily push arguments below that frame. Incoming
  // arguments use the stable frame pointer and must not receive this delta.
  if (BasePtr == MC6809::SS)
    Offset += SPAdj;

  // Fold imm into offset
  Offset += MI.getOperand(FIOperandNum + 1).getImm();''')),
    ]:
        relative = "llvm/lib/Target/MC6809/" + name
        file = ROOT / ".sources/llvm" / relative
        original = ROOT / ".tools" / (name + ".original")
        if not original.exists():
            original.write_bytes(file.read_bytes())
        before = original.read_text()
        after = transform(before)
        if after == before:
            raise RuntimeError("unexpected pinned realigned-frame source")
        if file.read_text() != after:
            file.write_text(after)
        patch += list(difflib.unified_diff(before.splitlines(True), after.splitlines(True),
                                         fromfile="a/" + relative, tofile="b/" + relative))
    # O0 LTO can retain internal, unreachable functions imported with the
    # nonreentrant attribute. They still need their target indices resolved.
    # A temporary super-root visits every SCC without changing call edges or
    # treating internal functions as externally callable. Traversal stays linear.
    relative = "llvm/lib/Target/MC6809/MC6809StaticStackAlloc.cpp"
    file = ROOT / ".sources/llvm" / relative
    original = ROOT / ".tools/MC6809StaticStackAlloc.cpp.original"
    if not original.exists():
        original.write_bytes(file.read_bytes())
    before = original.read_text()
    old = '''  for (auto I = scc_begin(&CG), E = scc_end(&CG); I != E; ++I) {
    SCCs.emplace_back();
    for (CallGraphNode *CGN : *I) {
      SCCID[CGN] = SCCs.size() - 1;
      SCCs.back().Nodes.push_back(CGN);
    }
  }'''
    new = '''  {
    // Unreachable internal definitions may survive at O0, retaining imported
    // nonreentrant attributes. scc_begin(&CG) only visits the external entry's
    // component and would leave those functions' TI_STATIC_STACK unresolved.
    CallGraphNode AllFunctions(&CG, nullptr);
    AllFunctions.addCalledFunction(nullptr, CG.getExternalCallingNode());
    for (auto &KV : CG)
      AllFunctions.addCalledFunction(nullptr, KV.second.get());
    for (auto I = scc_begin(&AllFunctions), E = scc_end(&AllFunctions); I != E; ++I) {
      if (I->size() == 1 && I->front() == &AllFunctions)
        continue;
      SCCs.emplace_back();
      for (CallGraphNode *CGN : *I) {
        SCCID[CGN] = SCCs.size() - 1;
        SCCs.back().Nodes.push_back(CGN);
      }
    }
    // The temporary edges own references; restore every original refcount.
    while (!AllFunctions.empty())
      AllFunctions.removeCallEdge(AllFunctions.begin());
  }'''
    if before.count(old) != 1:
        raise RuntimeError('unexpected pinned static-stack SCC traversal')
    after = before.replace(old, new)
    if file.read_text() != after:
        file.write_text(after)
    patch += list(difflib.unified_diff(before.splitlines(True), after.splitlines(True),
                                     fromfile="a/" + relative, tofile="b/" + relative))
    # A conditional and unconditional branch to the same destination can
    # survive fused-compare lowering. Generic relaxation redirects their one
    # shared CFG edge twice; remove the redundant conditional before it runs.
    relative = "llvm/lib/Target/MC6809/MC6809FinalLowering.cpp"
    file = ROOT / ".sources/llvm" / relative
    original = ROOT / ".tools/MC6809FinalLowering.cpp.original"
    if not original.exists():
        original.write_bytes(file.read_bytes())
    before = original.read_text()
    marker = "    MachineBasicBlock *LayoutNext = MBB.getNextNode();"
    replacement = """    // Both outcomes reach the same block, which need not be adjacent.
    // Keep one unconditional edge before BranchRelaxation can redirect it.
    if (L1 == L2) {
      CondMI->eraseFromParent();
      ++NumBranchOverBranchFolded;
      Changed = true;
      continue;
    }
    MachineBasicBlock *LayoutNext = MBB.getNextNode();"""
    if before.count(marker) != 1:
        raise RuntimeError("unexpected pinned final branch fold")
    after = before.replace(marker, replacement)
    if file.read_text() != after:
        file.write_text(after)
    patch += list(difflib.unified_diff(before.splitlines(True), after.splitlines(True),
                                     fromfile="a/" + relative, tofile="b/" + relative))
    from inline_asm_llvm import patch as inline_asm_patch
    patch += inline_asm_patch(ROOT)
    append_superoptimizer_patch(patch)
    (ROOT / "patches/llvm-mc6809-rust.patch").write_text("".join(patch))


if __name__ == "__main__":
    main()
