#!/usr/bin/env python3
"""Prepare only the pinned sources and assembler required for HDB-DOS IDE media."""
import json
from setup import ROOT, fetch, run


def main():
    lock=json.loads((ROOT/'toolchain.lock.json').read_text())['os9']
    (ROOT/'.tools').mkdir(exist_ok=True)
    for name in ('toolshed','lwtools'):
        pin=lock[name];repo=pin.get('repository','nitros9project/'+name)
        archive=fetch(f"https://codeload.github.com/{repo}/tar.gz/{pin['revision']}",ROOT/'.tools'/(name+'.tar.gz'),pin['sha256'])
        dest=ROOT/'.sources'/name;marker=dest/'.source-sha256'
        if not marker.exists():
            dest.mkdir(parents=True,exist_ok=True)
            run(['tar','xf',archive,'--strip-components=1','-C',dest])
            marker.write_text(pin['sha256']+'\n')
        elif marker.read_text().strip()!=pin['sha256']:
            raise RuntimeError(f'source pin mismatch: {dest}')
    run(['make','-j4'],cwd=ROOT/'.sources/lwtools')


if __name__=='__main__':main()
