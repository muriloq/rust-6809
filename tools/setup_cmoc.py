#!/usr/bin/env python3
"""Build pinned CMOC locally. Optional parser tools are extracted, not installed."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile

from setup import fetch

ROOT=Path(__file__).resolve().parents[1]


def main():
    parser=argparse.ArgumentParser(__doc__)
    parser.add_argument('--jobs',type=int,default=4)
    parser.add_argument('--local-parser-tools',action='store_true',help='fetch pinned Ubuntu x86-64 Flex/Bison packages into .tools')
    args=parser.parse_args()
    if args.jobs<1:parser.error('jobs must be positive')
    lock=json.loads((ROOT/'toolchain.lock.json').read_text())['benchmarks']
    pin=lock['cmoc'];prefix=ROOT/'.tools/cmoc';build=ROOT/'build/cmoc';build.mkdir(parents=True,exist_ok=True)
    archive=fetch(pin['url'],ROOT/'.tools'/f'cmoc-{pin["version"]}.tar.gz',pin['sha256'])
    source=ROOT/'.sources/cmoc'/f'cmoc-{pin["version"]}'
    if not (source/'configure').exists():
        source.parent.mkdir(parents=True,exist_ok=True)
        with tarfile.open(archive) as tar:tar.extractall(source.parent,filter='data')
    local=ROOT/'.tools/host-tools'
    if args.local_parser_tools:
        packages=ROOT/'.tools/host-packages';packages.mkdir(parents=True,exist_ok=True)
        for package in lock['local_parser_packages']:
            path=fetch(package['url'],packages/package['filename'],package['sha256'])
            subprocess.run(['dpkg-deb','-x',str(path),str(local)],check=True)
    paths=[local/'usr/bin',*(ROOT/'.sources/lwtools'/name for name in ['lwasm','lwlink','lwar'])]
    env=dict(os.environ,PATH=os.pathsep.join(map(str,paths))+os.pathsep+os.environ['PATH'])
    if (local/'usr/share/bison').exists():env['BISON_PKGDATADIR']=str(local/'usr/share/bison')
    for tool in ['bison','flex','lwasm','lwlink','lwar','make','g++','m4']:
        if not shutil.which(tool,path=env['PATH']):
            parser.error(f'missing {tool}; run setup_os9.py for LWTOOLS or use --local-parser-tools for Flex/Bison')
    lib=local/'usr/lib/x86_64-linux-gnu'
    if lib.exists():env['LDFLAGS']=f'-L{lib} -Wl,-rpath,{lib}'
    with (build/'reproduce.log').open('w') as log:
        for command in [[str(source/'configure'),'--prefix='+str(prefix)],['make',f'-j{args.jobs}'],['make','install']]:
            log.write(repr(command)+'\n');log.flush()
            subprocess.run(command,cwd=build,env=env,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=600)
    binary=prefix/'bin/cmoc'
    report=dict(source=pin,binary_sha256=hashlib.sha256(binary.read_bytes()).hexdigest(),
                version=subprocess.check_output([str(binary),'--version'],text=True).strip(),local_parser_packages=lock['local_parser_packages'])
    (build/'build-info.json').write_text(json.dumps(report,indent=2)+'\n')
    print(report['version'])
    return 0


if __name__=='__main__':sys.exit(main())
