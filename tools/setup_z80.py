#!/usr/bin/env python3
"""Download and extract pinned Ubuntu SDCC/Z80Ex packages locally (no root)."""
import hashlib,json,subprocess
from pathlib import Path
from setup import ROOT,fetch

def main():
    lock=json.loads((ROOT/'toolchain.lock.json').read_text())['z80_baseline']
    dest=ROOT/'.tools/z80';dest.mkdir(parents=True,exist_ok=True)
    (ROOT/'.tools/z80-packages').mkdir(parents=True,exist_ok=True)
    for package in lock['packages']:
        archive=fetch(package['url'],ROOT/'.tools/z80-packages'/package['filename'],package['sha256'])
        subprocess.run(['dpkg-deb','-x',str(archive),str(dest)],check=True)
    subprocess.run([str(dest/'usr/bin/sdcc'),'--version'],check=True)
if __name__=='__main__':main()
