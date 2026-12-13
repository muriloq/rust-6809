"""Extend the binary128 buffer convention to native Rust integer operations."""

def legalizer(text):
    text=text.replace('getActionDefinitionsBuilder(G_ABS).customFor({S8, S16, S32, S64});',
                      'getActionDefinitionsBuilder(G_ABS).customFor({S8, S16, S32, S64, S128});')
    marker='B.lowerFor({{S32, S16}, {S32, S8}, {S64, S16}, {S64, S8}})'
    assert text.count(marker)==1
    text=text.replace(marker,'B.lowerFor({{S128, S8}, {S128, S16}, {S128, S32}, {S128, S64}, {S32, S16}, {S32, S8}, {S64, S16}, {S64, S8}})')
    text=text.replace('.customFor({{S16, S1}, {S32, S1}, {S64, S1}, {S64, S32}});',
                      '.customFor({{S16, S1}, {S32, S1}, {S64, S1}, {S64, S32}, {S128, S1}});')
    marker='.libcallFor({S32, S64})\n        .clampScalar'
    assert text.count(marker)==2
    text=text.replace(marker,'.libcallFor({S32, S64})\n        .customFor({S128})\n        .clampScalar')
    text=text.replace('.customFor({S64}).minScalar(0, S8);','.customFor({S64, S128}).minScalar(0, S8);')
    old='getActionDefinitionsBuilder({G_SDIV, G_UDIV, G_SREM, G_UREM}).libcallFor(LegalLibcallScalars).clampScalar'
    assert text.count(old)==1
    text=text.replace(old,old.replace('.clampScalar','.customFor({S128}).clampScalar'))
    old='getActionDefinitionsBuilder({G_SHL, G_LSHR, G_ASHR})\n'
    assert text.count(old)==1
    text=text.replace(old,old+'      .customForCartesianProduct({S128}, {S1, S8, S16, S32, S64, S128})\n')
    start=text.index(old);end=text.index(';',start)
    shifts=text[start:end]
    shifts=shifts.replace('.clampScalar(0, S8, S32)', '.widenScalarToNextPow2(0, /*Min=*/8).clampScalar(0, S8, S32)')
    text=text[:start]+shifts+text[end:]
    # Move the shared buffer lowering ahead of the opcode switch, leaving
    # the existing narrower integer handlers exactly as they were.
    begin=text.index('  case G_FADD:\n',text.index('bool MC6809LegalizerInfo::legalizeCustom'))
    end=text.index('  case G_UMULH:\n',begin)
    block=text[begin:end]
    body=block[block.index('    MachineIRBuilder &B'):block.rindex('  }')]
    start=body.index('    const char *Name =');stop=body.index('    if (!Helper.createLibcall',start)
    body=body[:start]+body[stop:]
    old='''    for (unsigned I = 1; I != 3; ++I)
      B.buildStore(MI.getOperand(I).getReg(), Ptr[I],
          MachinePointerInfo::getFixedStack(MF, FI[I]), Align(1));'''
    assert old in body
    body=body.replace(old,'''    for (unsigned I = 1; I != 3; ++I) {
      Register Value = MI.getOperand(I).getReg();
      if (MRI.getType(Value) != LLT::scalar(128))
        Value = B.buildZExt(LLT::scalar(128), Value).getReg(0);
      B.buildStore(Value, Ptr[I],
          MachinePointerInfo::getFixedStack(MF, FI[I]), Align(1));
    }''')
    text=text[:begin]+text[end:]
    cases={'G_FADD':'f128_add','G_FSUB':'f128_sub','G_FMUL':'f128_mul','G_FDIV':'f128_div',
           'G_MUL':'u128_mul','G_UMULH':'u128_umulh','G_SMULH':'u128_smulh',
           'G_UDIV':'u128_udiv','G_UREM':'u128_urem','G_SDIV':'u128_sdiv','G_SREM':'u128_srem',
           'G_SHL':'u128_shl','G_LSHR':'u128_lshr','G_ASHR':'u128_ashr'}
    early='''  const char *Name = nullptr;
  if (MI.getNumOperands() && MI.getOperand(0).isReg() &&
      MI.getOperand(0).isDef() &&
      MRI.getType(MI.getOperand(0).getReg()) == LLT::scalar(128)) {
    switch (MI.getOpcode()) {
    default: break;
'''+''.join('    case '+op+': Name = "__rust6809_'+name+'"; break;\n' for op,name in cases.items())+'''    }
  }
  if (Name) {
'''+body+'''  }
'''
    marker='  Helper.MIRBuilder.setInstrAndDebugLoc(MI);\n'
    # This setup is unique to legalizeCustom at the pinned revision.
    start=text.index('bool MC6809LegalizerInfo::legalizeCustom')
    prefix=text[:start];tail=text[start:]
    assert tail.count(marker)==1
    return prefix+tail.replace(marker,marker+early,1)
