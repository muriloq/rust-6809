"""GlobalISel asm-goto lowering, including outputs on indirect edges."""
import difflib


def patch(root):
    files = {}

    def edit(name, old, new):
        relative = 'llvm/' + name
        if relative not in files:
            path = root / '.sources/llvm' / relative
            original = root / '.tools' / (path.name + '.inline-asm.original')
            if not original.exists():
                original.write_bytes(path.read_bytes())
            before = original.read_text()
            files[relative] = [before, before]
        text = files[relative][1]
        if text.count(old) != 1:
            raise RuntimeError('unexpected inline asm source: ' + relative + ': ' + old[:90])
        files[relative][1] = text.replace(old, new)

    header = 'include/llvm/CodeGen/GlobalISel/InlineAsmLowering.h'
    edit(header, 'class CallBase;', 'class CallBase;\nclass BasicBlock;\nclass MachineBasicBlock;')
    edit(header, '''                          GetOrCreateVRegs) const;''', '''                          GetOrCreateVRegs,
                      std::function<MachineBasicBlock &(const BasicBlock &)>
                          GetMBB = {},
                      MachineBasicBlock *OutputMBB = nullptr) const;''')
    lower = 'lib/CodeGen/GlobalISel/InlineAsmLowering.cpp'
    edit(lower, '#include "llvm/IR/Module.h"', '#include "llvm/IR/Module.h"\n#include "llvm/IR/Instructions.h"')
    edit(lower, '''    std::function<ArrayRef<Register>(const Value &Val)> GetOrCreateVRegs)
    const {''', '''    std::function<ArrayRef<Register>(const Value &Val)> GetOrCreateVRegs,
    std::function<MachineBasicBlock &(const BasicBlock &)> GetMBB,
    MachineBasicBlock *OutputMBB) const {''')
    edit(lower, '''      assert(OpInfo.Type != InlineAsm::isLabel &&
             "GlobalISel currently doesn't support callbr");
      OpInfo.ConstraintVT = MVT::Other;''', '''      // ParseConstraints already associates labels with their IR blocks.
      OpInfo.ConstraintVT = MVT::Other;''')
    edit(lower, 'auto Inst = MIRBuilder.buildInstrNoInsert(TargetOpcode::INLINEASM)', '''auto Inst = MIRBuilder.buildInstrNoInsert(isa<CallBrInst>(Call)
                                               ? TargetOpcode::INLINEASM_BR
                                               : TargetOpcode::INLINEASM)''')
    edit(lower, '''    case InlineAsm::isInput:
    case InlineAsm::isLabel: {''', '''    case InlineAsm::isLabel: {
      if (!GetMBB)
        return false;
      Inst.addImm(InlineAsm::Flag(InlineAsm::Kind::Imm, 1));
      Inst.addMBB(&GetMBB(*cast<BasicBlock>(OpInfo.CallOperandVal)));
      break;
    }
    case InlineAsm::isInput: {''')
    # Output copies belong to the fallthrough edge, not after a terminator.
    # Indirect edges read the original assembly definitions via landingpads.
    edit(lower, '      Register SrcReg = OpInfo.Regs[0];', '''      Register SrcReg = OpInfo.Regs[0];
      if (OutputMBB && SrcReg.isPhysical())
        OutputMBB->addLiveIn(SrcReg);''')
    old = '  // Finally, copy the output operands into the output registers\n'
    edit(lower, old, '''  MachineIRBuilder OutputBuilder(MIRBuilder.getState());
  if (OutputMBB)
    OutputBuilder.setInsertPt(*OutputMBB, OutputMBB->end());

''' + old)
    before, after = files['llvm/' + lower]
    start = after.index('  // Finally, copy the output operands')
    end = after.index('\nbool InlineAsmLowering::lowerAsmOperandForConstraint', start)
    after = after[:start] + after[start:end].replace('MIRBuilder.build', 'OutputBuilder.build') + after[end:]
    files['llvm/' + lower][1] = after

    translator = 'lib/CodeGen/GlobalISel/IRTranslator.cpp'
    edit(translator, '  bool translateInlineAsm(const CallBase &CB, MachineIRBuilder &MIRBuilder);', '''  bool translateInlineAsm(const CallBase &CB, MachineIRBuilder &MIRBuilder,
                          MachineBasicBlock *OutputMBB = nullptr);''')
    edit(translator, '''bool IRTranslatorImpl::translateInlineAsm(const CallBase &CB,
                                          MachineIRBuilder &MIRBuilder) {''', '''bool IRTranslatorImpl::translateInlineAsm(const CallBase &CB,
                                          MachineIRBuilder &MIRBuilder,
                                          MachineBasicBlock *OutputMBB) {''')
    edit(translator, '''      MIRBuilder, CB, [&](const Value &Val) { return getOrCreateVRegs(Val); });''', '''      MIRBuilder, CB, [&](const Value &Val) { return getOrCreateVRegs(Val); },
      [&](const BasicBlock &BB) -> MachineBasicBlock & { return getMBB(BB); },
      OutputMBB);''')
    edit(translator, '''  case Intrinsic::assume:
''', '''  case Intrinsic::callbr_landingpad: {
    // InlineAsmPrepare gives each indirect edge its own SSA definition.
    const auto *CBR = cast<CallBrInst>(CI.getArgOperand(0));
    ArrayRef<Register> Sources = getOrCreateVRegs(*CBR);
    ArrayRef<Register> Results = getOrCreateVRegs(CI);
    if (Sources.size() != Results.size())
      return false;
    for (unsigned N = 0; N != Results.size(); ++N) {
      Register Source = Sources[N];
      // Bypass fallthrough-only output copies, just as SelectionDAG does.
      while (Source.isVirtual()) {
        MachineInstr *Def = MRI->getVRegDef(Source);
        if (!Def)
          return false;
        if (Def->getOpcode() != TargetOpcode::COPY)
          break;
        Source = Def->getOperand(1).getReg();
      }
      if (Source.isPhysical())
        MIRBuilder.getMBB().addLiveIn(Source);
      MIRBuilder.buildCopy(Results[N], Source);
    }
    return true;
  }
  case Intrinsic::assume:
''')
    edit(translator, '''  Intrinsic::ID IID = I.getIntrinsicID();
  if (I.isInlineAsm()) {
    // FIXME: inline asm is not yet supported for callbr in GlobalISel. As soon
    // as we add support, we need to handle the indirect asm targets, see
    // SelectionDAGBuilder::visitCallBr().
    return false;
  }
  if (!translateIntrinsic(I, IID, MIRBuilder))
    return false;

  // Retrieve successors.
  SmallPtrSet<BasicBlock *, 8> Dests = {I.getDefaultDest()};
  MachineBasicBlock *Return = &getMBB(*I.getDefaultDest());''', '''  MachineBasicBlock *Default = &getMBB(*I.getDefaultDest());
  MachineBasicBlock *Return = Default;
  // A dedicated edge block permits PHI uses in a shared default destination
  // and keeps output copies after the asm but before any other instruction.
  if (I.isInlineAsm() && !I.getType()->isVoidTy()) {
    Return = MF->CreateMachineBasicBlock(I.getParent());
    // Like indirect landingpads, this edge captures fixed-register outputs.
    // Mark it so SSA verification and register allocation permit live-ins.
    Return->setIsInlineAsmBrIndirectTarget();
    MF->insert(std::next(CallBrMBB->getIterator()), Return);
    addMachineCFGPred({I.getParent(), I.getDefaultDest()}, Return);
    Return->addSuccessor(Default);
  }
  if (I.isInlineAsm()) {
    if (!translateInlineAsm(I, MIRBuilder, Return != Default ? Return : nullptr))
      return false;
  } else if (!translateIntrinsic(I, I.getIntrinsicID(), MIRBuilder)) {
    return false;
  }
  if (Return != Default) {
    MachineIRBuilder EdgeBuilder(*Return, Return->end());
    EdgeBuilder.buildBr(*Default);
  }

  SmallPtrSet<BasicBlock *, 8> Dests = {I.getDefaultDest()};''')
    edit(translator, '''    // Don't add duplicate machine successors.
    if (Dests.insert(Dest).second)
      addSuccessorWithProb(CallBrMBB, &Target, BranchProbability::getZero());''', '''    // The fallthrough edge may have its own output-copy block.
    if (Return != Default && Dest == I.getDefaultDest())
      addMachineCFGPred({I.getParent(), Dest}, CallBrMBB);
    if (Dests.insert(Dest).second ||
        (Return != Default && Dest == I.getDefaultDest() &&
         !CallBrMBB->isSuccessor(&Target)))
      addSuccessorWithProb(CallBrMBB, &Target, BranchProbability::getZero());''')

    # INLINEASM_BR deliberately is not an isTerminator instruction. Sinking
    # PHI constants past it leaves indirect edges without their incoming value.
    localizer = 'lib/CodeGen/GlobalISel/Localizer.cpp'
    edit(localizer, '      II = MBB.getFirstTerminatorForward();', '''      II = llvm::find_if(MBB, [](const MachineInstr &Inst) {
        return Inst.isTerminator() ||
               Inst.getOpcode() == TargetOpcode::INLINEASM_BR;
      });''')
    edit(localizer, '      while (II != MBB.end() && !Users.count(&*II))', '''      while (II != MBB.end() && !Users.count(&*II) &&
             II->getOpcode() != TargetOpcode::INLINEASM_BR)''')

    result = []
    for relative, (before, after) in files.items():
        path = root / '.sources/llvm' / relative
        if path.read_text() != after:
            path.write_text(after)
        result.extend(difflib.unified_diff(before.splitlines(True), after.splitlines(True),
                                          fromfile='a/' + relative, tofile='b/' + relative))
    return result
