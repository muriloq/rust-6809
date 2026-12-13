"""Focused checks that execution workloads retain their intended operations.

Indexed-mode checks decode postbytes from the object, independent of assembly
spacing or register selection. These are coverage gates, not text snapshots.
"""
import json
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def indexed_loads(dump):
    """Return (signed offset, displacement bits) for actual indexed LDBs."""
    found = set()
    for line in dump.splitlines():
        match = re.match(r'\s*[0-9a-f]+:\s*((?:[0-9a-f]{2} )+)\s*ldb\b', line)
        if not match:
            continue
        raw = bytes.fromhex(match[1])
        if len(raw) < 2 or raw[0] != 0xe6:
            continue
        post = raw[1]
        if not post & 0x80:
            offset = post & 31
            found.add((offset if offset < 16 else offset - 32, 5))
        elif post & 31 == 8 and len(raw) == 3:
            found.add((int.from_bytes(raw[2:], 'big', signed=True), 8))
        elif post & 31 == 9 and len(raw) == 4:
            found.add((int.from_bytes(raw[2:], 'big', signed=True), 16))
    return found


def check_case(folder, name, level):
    folder = Path(folder)
    if str(level) != '2':
        return {}
    ir = (folder / 'regression.ll').read_text()
    asm = (folder / 'regression.s').read_text()
    evidence = {}
    if name == 'abi_large_frame':
        dump = subprocess.check_output([str(ROOT / '.sources/mc6809/bin/mc6809-objdump'),
                                        '-d', str(folder / 'regression.o')], text=True)
        body = dump.split('<stress_frame_read>:', 1)[1].split('\nDisassembly of section', 1)[0]
        offsets = indexed_loads(body)
        required = {(15, 5), (16, 8), (127, 8), (128, 16),
                    (-16, 5), (-17, 8), (-128, 8), (-129, 16)}
        assert required <= offsets, f'missing indexed addressing coverage: {required - offsets}'
        evidence['indexed_offsets_and_bits'] = sorted(required)
        (folder / 'frame-disassembly.txt').write_text(body)
    if name in ('abi_register_pressure', 'abi_helper_clobber'):
        # Each independently loaded 32-bit source exists before the destructive
        # opaque call; their mixed-width truncations are selected afterwards.
        before, after = ir.split('call i16 @stress_clobber', 1) if 'call i16 @stress_clobber' in ir else ir.split('@stress_clobber(', 1)
        count = len(re.findall(r'load volatile i32', before))
        assert count >= 16, f'expected sixteen independent volatile loads, saw {count}'
        assert 'switch i16' in after, 'runtime selection was eliminated'
        evidence['volatile_live_sources'] = count
        if name == 'abi_helper_clobber':
            assert '@stress_identity(' in ir, 'helper operand barrier absent'
            assert '__mulsi3' in asm, 'variable multiply helper absent'
            assert re.search(r'__(?:udiv|umod|udivmod)si', asm), 'division/remainder helper absent'
            evidence['arithmetic_helpers'] = sorted(set(re.findall(r'__(?:mul|udiv|umod|udivmod)si\w*', asm)))
    if name in ('flow_phi_swap', 'flow_phi_rotate'):
        count = len(re.findall(r'\bphi i16\b', ir))
        required = 2 if name.endswith('swap') else 3
        assert count >= required, f'loop-carried values eliminated: {count} PHIs'
        evidence['word_phis'] = count
    if name == 'memory_overlap':
        assert 'call void @llvm.memmove.' in ir, 'runtime overlap copy eliminated'
        assert '@stress_observe(' in ir and re.search(r'load i8, ptr', ir), 'byte verification eliminated'
        evidence['runtime_memmove_and_byte_check'] = True
    if name == 'memory_page_crossing':
        assert 'call void @llvm.memcpy.' in ir, 'runtime non-overlap copy eliminated'
        assert '@stress_page_check(' in ir and '@stress_observe(' in ir, 'address/alias barriers absent'
        evidence['runtime_page_check_and_memcpy'] = True
    if name == 'memory_static_relocation':
        count = len(re.findall(r'load volatile ptr', ir))
        assert count >= 3, 'image-initialized pointer reads eliminated'
        assert re.search(r'call[^\n]*i16 %[^ (]+\(', ir), 'indirect callback eliminated'
        evidence['volatile_pointer_reads_and_indirect_call'] = count
    if name == 'abi_recursion':
        recursive_calls=re.findall(r'call[^\n]*@([^ (]*7recurse)\(',ir)
        assert len(recursive_calls)>=2 and len(set(recursive_calls))==1, 'recursive call eliminated'
        assert '[17 x i8]' in ir and ir.count('call void @stress_observe(')>=2, 'live local array/barriers eliminated'
        evidence['recursive_calls_and_live_local_array']=True
    if name == 'abi_indirect_nested':
        count=len(re.findall(r'call[^\n]*i16 %[^ (]+\(',ir))
        assert count>=2 and ir.count('load volatile ptr')>=2, 'nested indirect calls eliminated'
        evidence['indirect_calls']=count
    if name in ('flow_multi_join','flow_nested_break_continue'):
        count=len(re.findall(r'\bphi i16\b',ir))
        assert count>=4, 'multi-value loop joins eliminated'
        evidence['word_phis']=count
    if name == 'flow_call_between_compare_use':
        before,after=ir.split('call noundef i16 @stress_clobber(',1)
        assert before.count('load volatile i8')>=6, 'comparison capture eliminated'
        assert re.search(r'\b(?:shl|or|zext)\b',after), 'post-call consumption eliminated'
        evidence['captured_comparisons_across_call']=6
    if name == 'memory_unaligned':
        assert 'call void @stress_observe(' in ir and 'load volatile i8' in ir, 'opaque byte verification eliminated'
        assert re.search(r'load i16, ptr[^\n]*align 1',ir), 'unaligned word read eliminated'
        assert re.search(r'load i32, ptr[^\n]*align 1',ir), 'unaligned dword read eliminated'
        evidence['unaligned_reads_and_byte_checks']=True
    if evidence:
        (folder / 'stress-coverage.json').write_text(json.dumps(evidence, indent=2) + '\n')
    return evidence
