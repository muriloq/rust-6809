#!/usr/bin/env python3
"""Build the vendored portable binary128 runtime on host and MC6809."""
import argparse
import concurrent.futures
import hashlib
import json
import re
from pathlib import Path
import subprocess

from native_cc import compile_c,driver

ROOT=Path(__file__).resolve().parents[1]
PORT=ROOT/'runtime/softfloat'


def build(target='host',level='2',jobs=4,sanitize=False):
    if sanitize and target!='host':raise ValueError('UBSan is a host verification option')
    manifest=json.loads((PORT/'SOURCES.json').read_text())
    for name,expected in manifest['upstream_files'].items():
        if hashlib.sha256((PORT/name).read_bytes()).hexdigest()!=expected:
            raise RuntimeError('vendored SoftFloat source differs from pin: '+name)
    folder=ROOT/'build/f128'/('host-ubsan' if sanitize else target)/('O'+level)
    folder.mkdir(parents=True,exist_ok=True)
    sources=[ROOT/'runtime/f128.c',*sorted((PORT/'source').glob('*.c')),*sorted((PORT/'specialize').glob('*.c'))]
    flags=['-std=c99','-fno-strict-aliasing','-I'+str(PORT),'-I'+str(PORT/'include'),'-I'+str(PORT/'specialize')]
    sanitizer=['-fsanitize=undefined','-fno-sanitize-recover=all'] if sanitize else []
    def compile_one(source):
        obj=folder/(source.stem+'.o');log=folder/(source.stem+'.log')
        if target=='host':
            command=['cc','-O'+level,'-fPIC','-ffunction-sections','-fdata-sections',*flags,*sanitizer,'-c',str(source),'-o',str(obj)]
            with log.open('w') as stream:
                stream.write(repr(command)+'\n');stream.flush()
                subprocess.run(command,stdout=stream,stderr=subprocess.STDOUT,check=True)
        else:
            clang=driver(target)
            log.write_text('')
            compile_c(str(clang),source,obj,level,log,os9=target=='os9',extra_flags=flags)
            if re.search(r'^\s*(?:ldq|stq|ldw|stw|tfm|addr|subr|divd|divq|muld)\b',obj.with_suffix('.s').read_text(),re.M|re.I):
                raise RuntimeError('6309 instruction in original-6809 runtime: '+str(source))
        return obj
    with concurrent.futures.ThreadPoolExecutor(max_workers=jobs) as pool:objects=list(pool.map(compile_one,sources))
    archive=folder/'libcoco_f128.a'
    subprocess.run([str(ROOT/'.sources/mc6809/bin/llvm-ar'),'rcs',str(archive),*map(str,objects)],check=True)
    if target=='host':
        subprocess.run(['cc','-shared','-Wl,-z,defs',*sanitizer,'-o',str(folder/'libcoco_f128.so'),*map(str,objects)],check=True)
    record=dict(target=target,optimization=level,sanitizer='undefined' if sanitize else None,sources={str(s.relative_to(ROOT)):hashlib.sha256(s.read_bytes()).hexdigest() for s in sources},
                archive_sha256=hashlib.sha256(archive.read_bytes()).hexdigest())
    (folder/'build-info.json').write_text(json.dumps(record,indent=2)+'\n')
    return archive


if __name__=='__main__':
    parser=argparse.ArgumentParser(__doc__)
    parser.add_argument('--target',choices=['host','rom','decb','os9'],default='host')
    parser.add_argument('--opt',choices=['0','2'],default='2')
    parser.add_argument('--jobs',type=int,default=4)
    parser.add_argument('--sanitize',action='store_true')
    args=parser.parse_args()
    if args.jobs<1:parser.error('jobs must be positive')
    print(build(args.target,args.opt,args.jobs,args.sanitize))
