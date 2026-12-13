#!/usr/bin/env python3
"""Build an isolated LLVM mutant and require a runtime WRONG_RESULT.

The working backend, libraries, and sysroot are never modified. All sources,
commands, library hashes, assembly, and result packets stay in the output folder.
"""
import argparse
import difflib
import hashlib
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / 'build/llvm'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def ninja_command(target):
    text = subprocess.check_output([str(ROOT / '.tools/venv/bin/ninja'), '-C', str(BUILD),
                                    '-t', 'commands', '-s', target], text=True).strip()
    tokens = shlex.split(text)
    if tokens[:2] == [':', '&&']:
        tokens = tokens[2:]
    if tokens[-2:] == ['&&', ':']:
        tokens = tokens[:-2]
    if any(token in ('&&', ';', '|') for token in tokens):
        raise RuntimeError('unexpected compound build command')
    return tokens


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument('--output', type=Path, default=ROOT / 'build/mutation-carry')
    parser.add_argument('--kind', choices=['carry','xor-encoding'],default='carry')
    parser.add_argument('--check-reducer',action='store_true',help='exercise automatic reduction of a real target value discrepancy')
    args = parser.parse_args()
    folder = args.output.resolve()
    if folder.exists():
        parser.error(f'refusing to overwrite mutation evidence: {folder}')
    folder.mkdir(parents=True)
    library = BUILD / 'lib/libLLVM.so.24.0git'
    original_hash = digest(library)
    target=ROOT/'.sources/llvm/llvm/lib/Target/MC6809'
    if args.kind=='carry':
        source=target/'MC6809InstrInfo.cpp'
        original_source=source.read_text()
        anchor='\nbool MC6809InstrInfo::isJumpTableBranch'
        prefix,suffix=original_source.split(anchor,1)
        assert prefix.endswith('}\n')
        mutated=prefix[:-2]+'''  // MUTATION EXPERIMENT: discard incoming carry.
  AddCarryImmediateOpcode = AddImmediateOpcode;
  AddCarryIdxImmOpcode = AddIdxImmOpcode;
}
'''+anchor+suffix
        object_target='lib/Target/MC6809/CMakeFiles/LLVMMC6809CodeGen.dir/MC6809InstrInfo.cpp.o'
        archive_name='libLLVMMC6809CodeGen.a'
        case_id='abi_register_pressure'
    else:
        source=target/'MCTargetDesc/MC6809MCCodeEmitter.cpp'
        original_source=source.read_text()
        anchor='  uint64_t BinaryOpCode = getBinaryCodeForInstr(MI, Fixups, STI);'
        assert original_source.count(anchor)==1
        mutated=original_source.replace(anchor,anchor+'''
  // MUTATION EXPERIMENT: legal EOR assembly is incorrectly encoded as OR.
  auto Name = MCII.getName(MI.getOpcode());
  if (Name.starts_with("EORA") || Name.starts_with("EORB"))
    BinaryOpCode |= 2;
''')
        object_target='lib/Target/MC6809/MCTargetDesc/CMakeFiles/LLVMMC6809Desc.dir/MC6809MCCodeEmitter.cpp.o'
        archive_name='libLLVMMC6809Desc.a'
        case_id='int_bitwise'
    mutant_source = folder / source.name
    mutant_source.write_text(mutated)
    (folder / 'mutation.diff').write_text(''.join(difflib.unified_diff(original_source.splitlines(True),
        mutated.splitlines(True), fromfile=str(source), tofile=str(mutant_source))))
    obj = folder / (source.name+'.o')
    compile_args = ninja_command(object_target)
    for flag, replacement in [('-o', obj), ('-MF', folder / 'mutant.d'), ('-MT', obj)]:
        compile_args[compile_args.index(flag) + 1] = str(replacement)
    compile_args[compile_args.index('-c') + 1] = str(mutant_source)
    archive = folder / archive_name
    shutil.copyfile(BUILD / 'lib' / archive_name, archive)
    mutant_library = folder / library.name
    link_args = ninja_command('lib/libLLVM.so.24.0git')
    link_args[link_args.index('-o') + 1] = str(mutant_library)
    link_args = [str(archive) if item == 'lib/'+archive_name else item
                 for item in link_args if not item.startswith('-Wl,-rpath,')]
    with (folder / 'build.log').open('w') as log:
        def run(command):
            log.write(repr(command) + '\n'); log.flush()
            subprocess.run(command, cwd=BUILD, stdout=log, stderr=subprocess.STDOUT, check=True, timeout=300)
        run(compile_args)
        run([str(ROOT / '.sources/mc6809/bin/llvm-ar'), 'r', str(archive), str(obj)])
        run(link_args)
    (folder / 'libLLVM-24git.so').symlink_to(library.name)
    wrapper = folder / 'rustc-mutant'
    wrapper.write_text('#!/bin/sh\nexport LD_LIBRARY_PATH=' + shlex.quote(str(folder)) +
                       '${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}\nexec ' +
                       shlex.quote(str(ROOT / 'build/rust/host/stage1/bin/rustc')) + ' "$@"\n')
    wrapper.chmod(0o755)
    loader_env = dict(os.environ, LD_LIBRARY_PATH=str(folder) + os.pathsep + os.environ.get("LD_LIBRARY_PATH", ""))
    loader = subprocess.check_output(["ldd", str(ROOT / "build/rust/host/stage1/bin/rustc")], env=loader_env, text=True)
    (folder / "loader-libraries.txt").write_text(loader)
    assert str(mutant_library) in loader or str(folder / "libLLVM-24git.so") in loader, "mutant LLVM not selected by loader"
    command = [sys.executable, str(ROOT / 'tools/smoke.py'), '--target', 'rom',
               '--case', case_id, '--opt', '0', '--opt', '2',
               '--rustc', str(wrapper), '--llvm-library', str(mutant_library),
               '--results-dir', str(folder / 'results')]
    with (folder / 'execution.log').open('w') as log:
        code = subprocess.run(command, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT, timeout=300).returncode
    results = json.loads((folder / 'results/rom-summary.json').read_text())
    caught = [r['optimization'] for r in results if r['status'] == 'WRONG_RESULT' and r.get('host') == 'PASS']
    outcome = dict(original_sha256=original_hash, unchanged_sha256=digest(library),
                   mutant_sha256=digest(mutant_library), execution_exit=code,
                   detected_at_optimizations=caught, results=results)
    (folder / 'proof.json').write_text(json.dumps(outcome, indent=2) + '\n')
    assert original_hash == digest(library), 'working LLVM changed during experiment'
    assert source.read_text() == original_source, 'working source changed during experiment'
    assert set(caught) == {'0', '2'}, 'mutant must execute and produce wrong values at both optimization levels'
    assert all(all(v['status'] in ('PASS', 'WRONG_RESULT') for v in r['vectors']) for r in results), 'trap or runner failure is not a valid mutation proof'
    restored_command = [sys.executable, str(ROOT / 'tools/smoke.py'), '--target', 'rom',
                        '--case', case_id, '--results-dir', str(folder / 'restored')]
    with (folder / 'restored.log').open('w') as log:
        subprocess.run(restored_command, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT, timeout=300, check=True)
    restored = json.loads((folder / 'restored/rom-summary.json').read_text())
    assert len(restored) == 2 and all(r['status'] == 'PASS' and r['compiler_llvm_sha256'] == original_hash for r in restored)
    outcome['restored_results'] = restored
    (folder / 'proof.json').write_text(json.dumps(outcome, indent=2) + '\n')
    if args.check_reducer:
        command=[sys.executable,str(ROOT/'tools/differential.py'),'--seed','0x6809','--reuse-rom','--minimize-on-failure','--rustc',str(wrapper),'--llvm-library',str(mutant_library),'--output',str(folder/'generated')]
        with (folder/'reducer.log').open('w') as log:
            reduction_exit=subprocess.run(command,cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,timeout=600).returncode
        campaign=json.loads((folder/'generated/campaign-summary.json').read_text())
        seed=campaign['seeds'][0]
        reduction=json.loads((folder/'generated/seed-00006809/minimized/reduction.json').read_text())
        assert reduction_exit==1 and seed['reduction_exit']==0
        assert reduction['final_steps']<reduction['original_steps']
        from differential import run_program, discrepancies, render
        reduced=json.loads((folder/'generated/seed-00006809/minimized/program.json').read_text())
        evidence=Path(reduction['evidence'])
        observed=json.loads((evidence/'outcome.json').read_text())['results']
        original=json.loads((folder/'generated/seed-00006809/outcome.json').read_text())['results']
        assert discrepancies(observed) & discrepancies(original), 'reducer did not preserve the original discrepancy'
        assert (evidence/'generated.rs').read_text()==render(reduced), 'minimized source was not executed'
        control,code=run_program(reduced,folder/'minimized-control',reuse_rom=True)
        assert code==0 and len(control)==2
        outcome['automatic_reduction']=reduction
        outcome['minimized_production_control']=control
        (folder/'proof.json').write_text(json.dumps(outcome,indent=2)+'\n')
    print(f'PASS {args.kind} mutant detected as WRONG_RESULT at O0/O2; working LLVM unchanged and rerun passes')
    return 0


if __name__ == '__main__':
    sys.exit(main())
