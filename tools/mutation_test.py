#!/usr/bin/env python3
"""Build an isolated LLVM carry mutant and require a runtime WRONG_RESULT.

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
    args = parser.parse_args()
    folder = args.output.resolve()
    if folder.exists():
        parser.error(f'refusing to overwrite mutation evidence: {folder}')
    folder.mkdir(parents=True)
    library = BUILD / 'lib/libLLVM.so.24.0git'
    original_hash = digest(library)
    source = ROOT / '.sources/llvm/llvm/lib/Target/MC6809/MC6809InstrInfo.cpp'
    original_source = source.read_text()
    anchor = '\nbool MC6809InstrInfo::isJumpTableBranch'
    prefix, suffix = original_source.split(anchor, 1)
    assert prefix.endswith('}\n'), 'backend map builder moved; review mutant insertion'
    mutated = prefix[:-2] + '''  // MUTATION EXPERIMENT: discard incoming carry on byte additions.
  AddCarryImmediateOpcode = AddImmediateOpcode;
  AddCarryIdxImmOpcode = AddIdxImmOpcode;
}
''' + anchor + suffix
    mutant_source = folder / source.name
    mutant_source.write_text(mutated)
    (folder / 'mutation.diff').write_text(''.join(difflib.unified_diff(original_source.splitlines(True),
        mutated.splitlines(True), fromfile=str(source), tofile=str(mutant_source))))
    obj = folder / 'MC6809InstrInfo.cpp.o'
    compile_args = ninja_command('lib/Target/MC6809/CMakeFiles/LLVMMC6809CodeGen.dir/MC6809InstrInfo.cpp.o')
    for flag, replacement in [('-o', obj), ('-MF', folder / 'mutant.d'), ('-MT', obj)]:
        compile_args[compile_args.index(flag) + 1] = str(replacement)
    compile_args[compile_args.index('-c') + 1] = str(mutant_source)
    archive = folder / 'libLLVMMC6809CodeGen.a'
    shutil.copyfile(BUILD / 'lib/libLLVMMC6809CodeGen.a', archive)
    mutant_library = folder / library.name
    link_args = ninja_command('lib/libLLVM.so.24.0git')
    link_args[link_args.index('-o') + 1] = str(mutant_library)
    link_args = [str(archive) if item == 'lib/libLLVMMC6809CodeGen.a' else item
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
               '--case', 'abi_register_pressure', '--opt', '0', '--opt', '2',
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
                        '--case', 'abi_register_pressure', '--results-dir', str(folder / 'restored')]
    with (folder / 'restored.log').open('w') as log:
        subprocess.run(restored_command, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT, timeout=300, check=True)
    restored = json.loads((folder / 'restored/rom-summary.json').read_text())
    assert len(restored) == 2 and all(r['status'] == 'PASS' and r['compiler_llvm_sha256'] == original_hash for r in restored)
    outcome['restored_results'] = restored
    (folder / 'proof.json').write_text(json.dumps(outcome, indent=2) + '\n')
    print('PASS carry mutant detected as WRONG_RESULT at O0/O2; working LLVM unchanged and rerun passes')
    return 0


if __name__ == '__main__':
    sys.exit(main())
