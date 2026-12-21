#!/usr/bin/env python3
"""Build an opt-in SG8/SG12/SG24 and PMODE0/1/2 CoVDG companion from the pinned NitrOS-9 source.

All generated source/modules stay in --output. No installed driver or boot disk
is replaced. Upstream copyright/license notices remain in the generated source.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def patched_source(source, extension):
    changes = [
        ('GetStat             ldx       PD.RGS,y',
         'GetStat             ldx       PD.RGS,y\n'
         '                    cmpa      #$CC\n'
         '                    lbeq      ConsoleABI'),
        ('SetStat             comb',
         'SetStat             cmpa      #$CC\n'
         '                    lbeq      ConsoleSG\n'
         '                    comb'),
        ('                    emod', extension + '\n                    emod'),
    ]
    for old, new in changes:
        if source.count(old) != 1:
            raise ValueError('CoVDG source changed; expected one anchor: ' + old)
        source = source.replace(old, new)
    return source


def build(output, *, reject_alternate=False):
    output = Path(output).resolve()
    output.mkdir(parents=True, exist_ok=True)
    source = ROOT / '.sources/nitros9/level1/coco1/modules/covdg.asm'
    extension = ROOT / 'runtime/console_sg12_sg24.inc'
    generated = output / 'covdg-console.asm'
    driver_extension = extension.read_text()
    if reject_alternate:
        anchor = "ConsoleBitmap       puls      a"
        if driver_extension.count(anchor) != 1:
            raise ValueError("palette fault fixture anchor changed")
        driver_extension = driver_extension.replace(
            anchor, anchor + "\n                    bita      #8\n                    bne       ConsoleBad",
        )
    generated.write_text(patched_source(source.read_text(), driver_extension))
    defs = ROOT / '.sources/nitros9/defs'
    command = [str(ROOT / '.sources/lwtools/lwasm/lwasm'), '--6809', '--format=os9',
               '--no-warn=ifp1', '--pragma=pcaspcr,nosymbolcase,condundefzero,undefextern,dollarnotlocal,noforwardrefmax',
               '-I' + str(ROOT / '.sources/nitros9/recipes/coco/floppy'), '-I' + str(defs),
               '-Dcoco1=1', '-DH6309=0', '-DNOS9VER=3', '-DNOS9MAJ=3', '-DNOS9MIN=0',
               '--list=' + str(output / 'covdg-console.lst'), '--symbols',
               '-o' + str(output / 'covdg'), str(generated)]
    subprocess.run(command, check=True, cwd=output)
    evidence = dict(module='CoVDG', level=1, cpu='6809', abi={'getstat':204,'magic':17236,'version':2},
                    sources_sha256={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in [source, extension, Path(__file__)]},
                    rejects_alternate_palette=reject_alternate, module_bytes=(output / 'covdg').stat().st_size,
                    module_sha256=hashlib.sha256((output / 'covdg').read_bytes()).hexdigest(),
                    command=command, installed=False, execution='NOT_RUN')
    (output / 'build.json').write_text(json.dumps(evidence, indent=2) + '\n')
    return evidence


def main():
    parser=argparse.ArgumentParser(__doc__)
    parser.add_argument('--output', type=Path, default=ROOT/'build/console-driver')
    args=parser.parse_args()
    print(json.dumps(build(args.output), indent=2))


if __name__ == '__main__':
    main()
