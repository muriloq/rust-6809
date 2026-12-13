"""Reproducible GlobalISel binary128 lowering, composed by patch_llvm.py."""
import re


def legalizer(text):
    text=text.replace('  LLT S64 = LLT::scalar(64);','  LLT S64 = LLT::scalar(64);\n  LLT S128 = LLT::scalar(128);')
    text=text.replace('.legalFor({S32, S64}).widenScalarToNextPow2', '.legalFor({S32, S64, S128}).widenScalarToNextPow2')
    text=text.replace('G_MERGE_VALUES).legalForCartesianProduct({S16, S32, S64}, {S8, S16, S32})',
                      'G_MERGE_VALUES).legalForCartesianProduct({S16, S32, S64, S128}, {S8, S16, S32, S64})')
    text=text.replace('G_UNMERGE_VALUES).legalForCartesianProduct({S8, S16, S32}, {S16, S32, S64})',
                      'G_UNMERGE_VALUES).legalForCartesianProduct({S8, S16, S32, S64}, {S16, S32, S64, S128})')
    text=text.replace('G_FCONSTANT).customFor({S32, S64})','G_FCONSTANT).customFor({S32, S64, S128})')
    # Keep every pre-existing f32/f64 rule; only these four gain fp128.
    for opcode in ['G_FADD','G_FSUB','G_FMUL','G_FDIV']:
        text,count=re.subn(r'\b'+opcode+r',\s*','',text,count=1)
        if count!=1:raise RuntimeError('pinned FP legalizer moved: '+opcode)
    marker='  // G_FABS / G_FNEG go via'
    assert text.count(marker)==1
    text=text.replace(marker,'''  // Native binary128 is software arithmetic through a byte-buffer ABI.
  // Temporary 128-bit values are split to ordinary byte/word loads/stores;
  // there is no imaginary 128-bit physical register or C __int128 dependency.
  getActionDefinitionsBuilder({G_FADD, G_FSUB, G_FMUL, G_FDIV})
      .libcallFor({S32, S64}).customFor({S128});

'''+marker)
    marker='  case G_UMULH:\n  case G_SMULH: {'
    assert text.count(marker)==1
    text=text.replace(marker,'''  case G_FADD:
  case G_FSUB:
  case G_FMUL:
  case G_FDIV: {
    MachineIRBuilder &B = Helper.MIRBuilder;
    MachineFunction &MF = *MI.getMF();
    auto &Ctx = MF.getFunction().getContext();
    LLT P = LLT::pointer(0, 16);
    Type *PtrTy = PointerType::getUnqual(Ctx);
    int FI[3];
    Register Ptr[3];
    for (unsigned I = 0; I != 3; ++I) {
      FI[I] = MF.getFrameInfo().CreateStackObject(16, Align(1), false);
      Ptr[I] = B.buildFrameIndex(P, FI[I]).getReg(0);
    }
    for (unsigned I = 1; I != 3; ++I)
      B.buildStore(MI.getOperand(I).getReg(), Ptr[I],
          MachinePointerInfo::getFixedStack(MF, FI[I]), Align(1));
    const char *Name = MI.getOpcode() == G_FADD ? "__rust6809_f128_add" :
                       MI.getOpcode() == G_FSUB ? "__rust6809_f128_sub" :
                       MI.getOpcode() == G_FMUL ? "__rust6809_f128_mul" :
                                                  "__rust6809_f128_div";
    if (!Helper.createLibcall(Name, {{}, Type::getVoidTy(Ctx), 0},
          {{Ptr[0], PtrTy, 0}, {Ptr[1], PtrTy, 1}, {Ptr[2], PtrTy, 2}},
          CallingConv::C, LocObserver))
      return false;
    B.buildLoad(MI.getOperand(0).getReg(), Ptr[0],
        MachinePointerInfo::getFixedStack(MF, FI[0]), Align(1));
    MI.eraseFromParent();
    return true;
  }
'''+marker)
    return text
