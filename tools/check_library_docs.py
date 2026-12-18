#!/usr/bin/env python3
"""Check bilingual guide parity, generated sources, local links and feature isolation."""
import json
import re
import subprocess
import sys
import os
from pathlib import Path
from urllib.parse import unquote
ROOT=Path(__file__).resolve().parents[1]

def main():
    failures=[]
    languages=[ROOT/'docs'/language for language in ['pt-BR','en']]
    pages=[{p.name for p in folder.glob('*.md')}for folder in languages]
    if pages[0]!=pages[1]:failures.append('language page mismatch')
    for folder in [*languages,*(ROOT/'crates'/name for name in ['coco-runtime','coco-graphics','coco-video','coco-console'])]:
        for source in folder.glob('*.md'):
            # Markdown links in Rust string literals/code are not documentation links.
            prose=re.sub(r'```.*?```','',source.read_text(),flags=re.S)
            for target in re.findall(r'\]\(([^)]+)\)',prose):
                if re.match(r'[a-z]+:',target)or target.startswith('#'):continue
                name,_,fragment=unquote(target).partition('#')
                path=(source.parent/name).resolve()
                if not path.exists():failures.append(f'{source.relative_to(ROOT)}: missing {target}')
                elif re.fullmatch(r'L\d+',fragment)and int(fragment[1:])>len(path.read_text().splitlines()):
                    failures.append(f'{source.relative_to(ROOT)}: invalid source line {target}')
    subprocess.run([sys.executable,str(ROOT/'tools/build_library_docs.py'),'--check'],check=True,cwd=ROOT)
    manifests={}
    env=dict(os.environ,CARGO_HOME=str(ROOT/'.tools/cargo'),RUSTC=str(ROOT/'.tools/bootstrap/bin/rustc'))
    for name in ['coco-runtime','coco-graphics','coco-video','coco-console']:
        data=json.loads(subprocess.check_output([str(ROOT/'.tools/bootstrap/bin/cargo'),'metadata','--offline','--no-deps','--format-version','1','--manifest-path',str(ROOT/'crates'/name/'Cargo.toml')],env=env,cwd=ROOT))
        package=next(p for p in data['packages']if p['name']==name)
        manifests[name]=dict(features=package['features'],dependencies={d['name']:d for d in package['dependencies']})
    runtime=manifests['coco-runtime']
    for name in ['coco-graphics','coco-video','coco-console']:
        if name in runtime.get('dependencies',{}):failures.append('runtime depends on '+name)
    console=manifests['coco-console']
    if console['features']['default']:failures.append('console default enables optional features')
    for name in ['coco-graphics','coco-video']:
        if not console['dependencies'][name].get('optional'):failures.append(name+' is mandatory in console')
    if manifests['coco-graphics']['features']['default']:failures.append('graphics default enables optional features')
    for example in json.loads((ROOT/'tests/library_examples.json').read_text()):
        for field in ['manifest','source']:
            if not (ROOT/example[field]).is_file():failures.append('missing '+example[field])
        code=(ROOT/example['source']).read_text()
        if 'fn coco_main'not in code or '#[panic_handler]'not in code:failures.append('incomplete program '+example['id'])
    if failures:
        print('\n'.join(failures),file=sys.stderr);return 1
    print('PASS: bilingual pages, source links, complete examples and dependency isolation')
    return 0
if __name__=='__main__':raise SystemExit(main())
