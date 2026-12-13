#!/usr/bin/env python3
"""Check Vec reclamation's oracle using an isolated no-deallocation assembly mutant."""
import argparse,json,re,shutil,subprocess
from pathlib import Path
from smoke import ROOT,build_rom,command,execute
from native_cc import driver


def main():
    p=argparse.ArgumentParser(__doc__)
    p.add_argument('--source-results',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    args=p.parse_args();out=args.output.resolve()
    if out.exists():p.error('refusing to overwrite mutation evidence')
    out.mkdir(parents=True);rows=[]
    for opt in ['0','2']:
        source=args.source_results/'rom/library_alloc'/('O'+opt)
        original=json.loads((source/'result.json').read_text())
        if original['status']!='PASS':raise RuntimeError('working source must pass before mutation')
        folder=out/('O'+opt);folder.mkdir()
        case=json.loads((source/'vectors.json').read_text())
        text=(source/'regression.s').read_text()
        text,count=re.subn(r'(?m)^([^\n:]*Arena[^\n:]*10deallocate[^\n:]*):\n',r'\1:\n\trts\n',text)
        if count!=1:raise RuntimeError('expected one out-of-line Arena::deallocate')
        assembly=folder/'mutant.s';assembly.write_text(text)
        archive=folder/'regression.o';shutil.copyfile(source/'regression.o',archive)
        ar=ROOT/'.sources/mc6809/bin/llvm-ar'
        members=subprocess.check_output([ar,'t',archive],text=True).splitlines()
        members=[n for n in members if n.startswith('regression.regression.') and '-cgu.0.' in n]
        if len(members)!=1:raise RuntimeError('ambiguous Rust code archive member')
        obj=folder/members[0]
        command([driver('rom'),'-mcpu=mc6809','-c',assembly,'-o',obj],folder/'build.log','ASSEMBLE_OR_LINK_FAIL')
        command([ar,'r',archive,obj],folder/'build.log','ASSEMBLE_OR_LINK_FAIL')
        shutil.copyfile(source/'coco_runtime.o',folder/'coco_runtime.o')
        build_rom(folder,opt,str(driver('rom')),ROOT/'build/sysroot/lib/rustlib/mc6809-unknown-none/lib',[folder/'coco_runtime.o'],patched_c=True)
        values=execute(folder,case['vectors'],'rom',folder/'test.rom',reuse_rom=True)
        detected=all(v['status']=='WRONG_RESULT' and v.get('actual')==2 for v in values)
        rows.append(dict(opt=opt,status='PASS' if detected else 'FAIL',mutation='Arena::deallocate returns immediately',vectors=values))
        (folder/'result.json').write_text(json.dumps(rows[-1],indent=2)+'\n')
    status='PASS' if all(r['status']=='PASS' for r in rows) else 'FAIL'
    (out/'summary.json').write_text(json.dumps(dict(status=status,results=rows),indent=2)+'\n')
    print(status,flush=True)
    return 0 if status=='PASS' else 1


if __name__=='__main__':raise SystemExit(main())
