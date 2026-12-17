"""Check retained operations, independently of instruction spelling/register choice."""
import re
from pathlib import Path


def inspect_operations(folder,name,level):
    ir=(Path(folder)/'regression.ll').read_text()
    asm=(Path(folder)/'regression.s').read_text()
    helper_ir_path=Path(folder)/'api_verifier.ll'
    helper_asm_path=Path(folder)/'api_verifier.s'
    helper_ir=helper_ir_path.read_text() if helper_ir_path.exists() else ''
    helper_asm=helper_asm_path.read_text() if helper_asm_path.exists() else ''
    combined_asm=asm+'\n'+helper_asm
    def require(pattern,description):
        if not re.search(pattern,ir):raise ValueError(name+': eliminated '+description)
    if name=='combo_api_core_atomics':
        require(r'call[^\n]*byte_ops','non-inlined byte atomic operation group')
        require(r'call[^\n]*word_ops','non-inlined word atomic operation group')
        for op in ('load','store','exchange','compare_exchange','fetch_add','fetch_sub','fetch_and','fetch_or','fetch_xor','fetch_nand'):
            for width in ('1','2'):
                if '__atomic_'+op+'_'+width not in asm:
                    lowered_sub=(op=='fetch_sub' and '__atomic_fetch_add_'+width in asm and
                                 re.search(r'atomicrmw add ptr [^,]+, i(?:8|16) -\d+',ir))
                    if not lowered_sub:raise ValueError(name+': missing target helper __atomic_'+op+'_'+width)
    if name=='core_api_slice_transpose':
        require(r'lshr i16 %c, 2','runtime-selected search key')
        allocator_call='__rust_alloc' in asm or ('GlobalAlloc' in asm and '5alloc' in asm)
        if not allocator_call or 'try_reserve_exact' not in ir:
            raise ValueError(name+': Vec allocation/reservation was eliminated')
        if str(level)=='0':
            for operation in ('partition_point','binary_search_by_key','binary_search',
                              'try_fold','Option<core::result::Result<u16, u16>>>::transpose',
                              'Result<core::option::Option<u16>, u16>>::transpose'):
                if operation not in ir:raise ValueError(name+': missing typed IR path '+operation)
        else:
            require(r'br i1','runtime validation branches')
            require(r'switch i16 %','runtime Option/Result variant selection')
        result=dict(runtime_input_call=True,vec_reservation=True,search_and_transpose_operations=True)
        return result
    if name=='alloc_api_vec_mutation_matrix':
        for operation in ('reserve_exact','retain_mut','dedup_by_key','split_off','append','swap_remove'):
            if operation not in ir:raise ValueError(name+': missing retained Vec operation '+operation)
        if str(level)=='0':
            for operation in ('retain_mut','dedup_by_key','split_off','append','swap_remove'):
                if operation not in asm:raise ValueError(name+': operation has no emitted target symbol '+operation)
        require(r'br i1','runtime mutation/filter branches')
        result=dict(runtime_input_call=True,vec_mutations=['retain_mut','dedup_by_key','split_off','append','swap_remove'])
        return result
    if name=='alloc_api_btreeset_algebra':
        for operation in ('E6insert','E5union','E12intersection','E3len'):
            if operation not in ir:raise ValueError(name+': missing retained set operation '+operation)
        if str(level)=='0':
            for operation in ('E6insert','E5union','E12intersection'):
                if operation not in asm:raise ValueError(name+': no emitted 6809 call for '+operation)
        require(r'br i1','runtime BTreeSet iteration/branch paths')
        result=dict(runtime_input_call=True,btreeset_operations=['insert','union','intersection','len'])
        return result
    if name in ('alloc_api_btreeset_difference','alloc_api_btreeset_symmetric_difference'):
        operation='E10difference' if name.endswith('_difference') and not name.endswith('_symmetric_difference') else 'E20symmetric_difference'
        if operation not in ir:raise ValueError(name+': set-difference path was eliminated')
        if str(level)=='0' and operation not in asm:
            raise ValueError(name+': no emitted 6809 call for '+operation)
        require(r'br i1','runtime set traversal/branch paths')
        result=dict(runtime_input_call=True,btreeset_operation=operation)
        return result
    btreeset_extended={
        'alloc_api_btreeset_range':['E5range'],
        'alloc_api_btreeset_retain':['E6retain'],
        'alloc_api_btreeset_split_off':['E9split_off'],
        'alloc_api_btreeset_append':['E6append'],
        'alloc_api_btreeset_remove':['E6remove'],
        'alloc_api_btreeset_pop_extremes':['E9pop_first','E8pop_last'],
    }
    if name in btreeset_extended:
        operations=btreeset_extended[name]
        external_helpers={
            'alloc_api_btreeset_retain':('btreeset_retain_case','retain'),
            'alloc_api_btreeset_split_off':('btreeset_split_off_case','split_off'),
            'alloc_api_btreeset_append':('btreeset_append_case','append'),
            'alloc_api_btreeset_remove':('btreeset_remove_case','remove'),
            'alloc_api_btreeset_pop_extremes':('btreeset_pop_extremes_case','pop_first'),
        }
        if name in external_helpers:
            helper,method=external_helpers[name]
            if helper not in ir:raise ValueError(name+': O0/O2 caller does not invoke the shared API adapter')
            body=re.search(r'^define[^\n]*@[^\n]*'+re.escape(helper)+r'[^\n]*\{(.*?)^\}',helper_ir,re.M|re.S)
            if not body or method not in body.group(1):
                raise ValueError(name+': adapter IR lost the '+method+' operation')
            if name=='alloc_api_btreeset_pop_extremes' and 'pop_last' not in body.group(1):
                raise ValueError(name+': adapter IR lost the pop_last operation')
        for operation in operations:
            if operation not in ir:raise ValueError(name+': BTreeSet operation was eliminated: '+operation)
            if str(level)=='0' and operation not in combined_asm:
                raise ValueError(name+': no emitted 6809 call for '+operation)
        require(r'br i1','runtime BTreeSet operation/control-flow path')
        return dict(runtime_input_call=True,btreeset_operations=operations)
    btreemap_extended={
        'alloc_api_btreemap_range':('btreemap_range_case',['range']),
        'alloc_api_btreemap_retain':('btreemap_retain_case',['retain']),
        'alloc_api_btreemap_split_off':('btreemap_split_off_case',['split_off']),
        'alloc_api_btreemap_append':('btreemap_append_case',['append']),
        'alloc_api_btreemap_append_large_os9':('btreemap_append_large_case',['append']),
        'alloc_api_btreemap_remove_entry':('btreemap_remove_entry_case',['remove_entry']),
        'alloc_api_btreemap_pop_extremes':('btreemap_pop_extremes_case',['pop_first','pop_last']),
    }
    if name in btreemap_extended:
        helper,operations=btreemap_extended[name]
        if helper not in ir:raise ValueError(name+': caller does not invoke its shared API adapter')
        body=re.search(r'^define[^\n]*@[^\n]*'+re.escape(helper)+r'[^\n]*\{(.*?)^\}',helper_ir,re.M|re.S)
        if not body:raise ValueError(name+': missing shared BTreeMap helper IR')
        for operation in operations:
            if operation not in body.group(1):raise ValueError(name+': BTreeMap helper lost '+operation)
            if str(level)=='0' and operation not in helper_asm:
                raise ValueError(name+': helper has no emitted 6809 operation '+operation)
        require(r'br i1','runtime BTreeMap operation/control-flow path')
        return dict(runtime_input_call=True,btreemap_operations=operations,shared_helper=helper)
    else:
        if name!='combo_api_core_atomics':
            require(r'call[^\n]*8exercise[^\n]*i16[^,\n]*%','runtime operands to noninlined exercise')
    result=dict(runtime_input_call=True)
    if name=='combo_api_inline_asm':
        require(r'asm sideeffect(?: alignstack)? "tfr \$\{0\}, \$\{0\}"','MC6809 generic register operand')
        result['inline_assembly']='generic i16 register operand retained'
    if str(level)!='2':return result
    if name=='combo_api_core_atomics':
        require(r'atomicrmw add ptr','runtime 8-bit/16-bit fetch-add')
        require(r'cmpxchg ptr','compare-exchange operations')
        result['atomic_ir_operations']='atomicrmw and cmpxchg retained'
    if name=='combo_api_intrinsics_bits':
        ops=['bitreverse.i16','bswap.i16','ctlz.i16','cttz.i16','fshl.i16','umul.with.overflow.i16']
        for op in ops:require(r'call[^\n]*@llvm\.'+re.escape(op),op)
        result['llvm_bit_operations']=ops
    if name in ['combo_api_intrinsics_memory','combo_api_deque_heap','combo_api_string']:
        require(r'call[^\n]*@llvm\.memmove\.', 'overlapping movement')
        result['retained_memmove']=True
    if name=='combo_api_intrinsics_memory':
        for op in ['memcpy','memset']:require(r'call[^\n]*@llvm\.'+op+r'\.',op)
        require(r'load volatile i16','word reads including canaries')
        require(r'store volatile i16','volatile witness')
        result['memory_copy_fill_and_volatile_checks']=True
    if name=='combo_api_btree':
        require(r'call[^\n]*remove','map removal')
        require(r'call[^\n]*api_verifier[^\n]*6finish','independent checker call')
        result['removal_and_checker_calls']=True
    if name=='combo_api_btree_retain':
        require(r'BTreeMaphtE6retain','BTreeMap::retain specialization')
        require(r'br i1','runtime keep/remove predicate')
        result['retain_and_runtime_predicate']=True
    if name=='combo_api_deque_heap':
        require(r'call[^\n]*make_contiguous','deque rearrangement')
        require(r'call[^\n]*pop','heap pop')
        result['deque_rearrangement_and_heap_calls']=True
    if name in ['combo_api_enum_niches','combo_api_uninit_drop','combo_api_packed_aggregate']:
        require(r'alloca[^\n]*align 16','aligned stack frame')
        require(r'load volatile i16','live frame witness')
        helper={'combo_api_enum_niches':'step','combo_api_uninit_drop':'transfer','combo_api_packed_aggregate':'api_wire_probe'}[name]
        require(r'call[^\n]*'+helper,'aggregate call '+helper)
        result['aligned_frame_and_aggregate_call']=helper
    if name=='combo_api_iterators':
        require(r'br i1','runtime iteration/branches')
        require(r'\bmul (?:nuw |nsw )*i32\b','runtime fold')
        result['runtime_fold_and_branches']=True
    return result
