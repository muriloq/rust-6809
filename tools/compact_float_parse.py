"""Select upstream's exact decimal fallback in the isolated size-oriented core.

The fallback already handles all valid decimal inputs with round-to-nearest,
ties-to-even. Avoid retaining the ~10 KiB Eisel-Lemire cache on a 64 KiB machine.
The upstream syntax/sign/NaN/infinity and final bit assembly stay unchanged.
"""


def apply(source):
    start = source.index('    // If significant digits were truncated,')
    stop = source.index('\n    let mut float = biased_fp_to_float::<F>(fp);', start)
    original = source[start:stop]
    if ('let mut fp = compute_float::<F>' not in original or
            'fp = parse_long_mantissa::<F>(s);' not in original):
        raise ValueError('pinned dec2flt fallback layout changed')
    nested = '\n'.join('    ' + line if line else '' for line in original.splitlines())
    return source[:start] + '''    let fp = if cfg!(coco_compact_float_parse) {
        // Same correctly-rounded fallback used by upstream on ambiguous inputs.
        parse_long_mantissa::<F>(s)
    } else {
''' + nested + '''
        fp
    };
''' + source[stop:]
