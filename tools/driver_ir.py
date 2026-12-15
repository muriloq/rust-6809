"""Focused structural check: optimized tests must actually load their canaries."""
import re


def volatile_guards(ir, size, offsets):
    name = r'%[\w.$-]+'
    roots = re.findall(r'(' + name + r') = alloca \[' + str(size) + r' x i8\]', ir)
    if len(roots) != 1:
        raise ValueError('expected one guarded stack buffer of '+str(size)+' bytes')
    root = roots[0]
    pointers = {0: [root]}
    for register, offset in re.findall(
            r'(' + name + r') = getelementptr[^\n]*?i8, ptr ' + re.escape(root) + r', i\d+ (\d+)', ir):
        pointers.setdefault(int(offset), []).append(register)
    loaded = set(re.findall(r'load volatile i8, ptr (' + name + r')(?:,|\s)', ir))
    missing = [offset for offset in offsets if not loaded.intersection(pointers.get(offset, []))]
    if missing:
        raise ValueError('optimized canary loads missing at offsets '+str(missing))
    return dict(buffer_bytes=size, volatile_guard_offsets=list(offsets))
