"""OS-9 pointer compares when a realigned frame leaves only X allocatable."""
def instruction_info(text):
    old='  unsigned Opc = MI.getOpcode();\n\n  // A FAKE_USE exists only'
    new='''  unsigned Opc = MI.getOpcode();

  // OS-9 reserves U, and a realigned frame reserves Y. If the left
  // pointer spills while the right pointer occupies X, reloading the left
  // would demand two simultaneous INDEX16 registers. Commute the compare
  // (including its predicate) and compare the remaining register with the
  // spilled left operand directly. No second index register is required.
  if (!DisableMemFold && Opc == MC6809::CompareBranch_ptr_Reg &&
      Ops.size() == 1 && Ops[0] == 1) {
    auto CC = static_cast<MC6809CC::CondCode>(MI.getOperand(0).getImm());
    auto Swapped = MC6809CC::getSwappedCondition(CC);
    if (Swapped == MC6809CC::RA)
      return nullptr;
    return BuildMI(*MI.getParent(), InsertPt, MI.getDebugLoc(),
                   get(MC6809::CompareBranch_ptr_Mem))
        .addImm(Swapped).add(MI.getOperand(2))
        .addFrameIndex(FrameIndex, 0).addImm(0).add(MI.getOperand(3));
  }

  // A FAKE_USE exists only'''
    if text.count(old)!=1:raise ValueError('pinned pointer spill fold changed')
    return text.replace(old,new)


def target_machine(text):
    text=text.replace('#include "MC6809.h"','#include "MC6809.h"\n#include "MC6809RegisterInfo.h"\n#include "llvm/CodeGen/MachineRegisterInfo.h"')
    marker='static cl::opt<bool> EnableIndexIV'
    assert text.count(marker)==1
    text=text.replace(marker,'static cl::opt<bool> OS9SplitRegAlloc("mc6809-os9-split-regalloc", cl::init(false), cl::Hidden,\n    cl::desc("Allocate the single OS-9 index register before general registers"));\n\n'+marker)
    declaration='  void addOptimizedRegAlloc() override;'
    assert text.count(declaration)==1
    text=text.replace(declaration,declaration+'\n  bool addRegAssignAndRewriteOptimized() override;')
    marker='void MC6809PassConfig::addOptimizedRegAlloc() {'
    assert text.count(marker)==1
    text=text.replace(marker,'''bool MC6809PassConfig::addRegAssignAndRewriteOptimized() {
  if (OS9SplitRegAlloc && TM->getTargetTriple().isOSOS9() && usingDefaultRegAlloc())
    addPass(createBasicRegisterAllocator(
        [](const TargetRegisterInfo &TRI, const MachineRegisterInfo &MRI, Register Reg) {
          return MC6809::INDEX16RegClass.hasSubClassEq(MRI.getRegClass(Reg)) &&
                 TRI.getReservedRegs(MRI.getMF()).test(MC6809::IY);
        }));
  return TargetPassConfig::addRegAssignAndRewriteOptimized();
}

'''+marker)
    return text
