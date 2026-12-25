#!/usr/bin/env python3
"""Build bilingual API catalogs and complete example pages from actual sources."""
import argparse,hashlib,json,os,re,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
CRATES=['coco-runtime','coco-graphics','coco-video','coco-console']
DESCRIPTIONS={
'all-ram':('Executa código e dados na RAM alta, verifica um arquivo de troca de 40 KiB com cache de 8 KiB, restaura um buffer inteiro e retorna ao BASIC. Use cache6 para cache de 6 KiB.','Executes code and data in upper RAM, verifies a 40 KiB swap file with an 8 KiB cache, restores a whole buffer and returns to BASIC. Use cache6 for a 6 KiB cache.'),
'runtime-io':('Saída textual sem dependência gráfica; imprime RUNTIME IO OK.','Text output without graphics dependencies; prints RUNTIME IO OK.'),
'runtime-files':('Cria DEMO.TXT, escreve COCO RUST e verifica a releitura binária.','Creates DEMO.TXT, writes COCO RUST and verifies binary readback.'),
'runtime-input':('Consulta uma tecla sem bloquear; se não houver tecla, espera. Consome o primeiro evento e restaura as opções.','Checks for a key without blocking, then waits if none is ready. Consumes the first event and restores options.'),
'graphics-ram':('Desenha retângulo, círculo e texto em RAM; não muda o vídeo exibido.','Draws a rectangle, circle and text in RAM; does not change the displayed video.'),
'graphics-sg24':('Demonstra escrita de par, rejeição de conflito, preservação e recoloração do vizinho, em RAM.','Demonstrates pair writes, conflict rejection, preservation and neighbor recoloring in RAM.'),
'graphics-aspect':('Desenha em PMODE 3 com coordenadas lógicas quadradas e verifica a região resultante.','Draws in PMODE 3 with square logical coordinates and checks the resulting region.'),
'video-hdb':('Apresenta um círculo em PMODE 4 por um intervalo curto e restaura o modo anterior. Exige RAM reservada.','Presents a PMODE 4 circle briefly and restores the previous mode. Requires reserved RAM.'),
'video-os9':('Abre um dispositivo VDG dedicado, desenha com memória mapeada, espera e libera os recursos.','Opens a dedicated VDG device, draws through mapped memory, waits and releases resources.'),
'console-native':('Escreve texto e ANSI no VDG nativo, sem dependências gráficas.','Writes text and ANSI on native VDG without graphics dependencies.'),
'console-fonts':('Usa 51 colunas, altera o glifo A em RAM e desenha novamente. Exige RAM de vídeo reservada.','Uses 51 columns, edits glyph A in RAM and draws again. Requires reserved video RAM.'),
'graphics-embedded':('Habilita somente a integração opcional DrawTarget e desenha num canvas SG24 com política explícita.','Enables the optional DrawTarget integration and draws on an SG24 canvas with an explicit policy.'),
}

def public_items(source):
 # Include conditional declarations in the Markdown catalog; host rustdoc alone
 # cannot show OS-9/6809-only APIs. Full source links retain all cfg/safety detail.
 pattern=re.compile(r'\bpub\s+(?:(?:const\s+(?=fn)|unsafe\s+)?(?:extern\s+"[^"]+"\s+)?)?(fn|struct|enum|trait|type|const|static|mod)\s+([A-Za-z_]\w*)')
 for match in pattern.finditer(source):
  kind,name=match.groups();start=match.start();i=match.end();paren=bracket=angle=0
  while i<len(source):
   c=source[i]
   if c=='(':paren+=1
   elif c==')':paren-=1
   elif c=='[':bracket+=1
   elif c==']':bracket-=1
   elif c=='<':angle+=1
   elif c=='>' and i>0 and source[i-1]!='-':angle=max(0,angle-1)
   if paren==0 and bracket==0 and angle==0 and c in '{;=':break
   i+=1
  signature=source[start:i].strip()
  # Type aliases have a meaningful right hand side; constants need their type,
  # not hundreds of bytes of font data.
  if kind=='type':
   end=source.find(';',i);signature=source[start:end+1].strip()
  elif kind in ['enum','trait','struct'] and i<len(source)and source[i]=='{':
   depth=1;end=i+1
   while end<len(source)and depth:
    if source[end]=='{':depth+=1
    elif source[end]=='}':depth-=1
    end+=1
   if end-i<5000:signature=source[start:end].strip()
  else:signature+=';' if kind in ['const','static','mod']else' { … }'
  # Include the attached documentation block, excluding preceding implementation.
  before=source[:start].splitlines();docs=[]
  for line in reversed(before[-36:]):
   stripped=line.strip()
   if not stripped:continue
   if stripped.startswith('///'):docs.append(stripped[3:].strip())
   elif stripped.startswith('#[doc = '):
    try:docs.append(json.loads(stripped[len('#[doc = '):-1]))
    except (ValueError,TypeError):pass
   elif stripped.startswith('#['):continue
   else:break
  yield name,source.count('\n',0,start)+1,signature,'\n'.join(reversed(docs))

def rendered():
 specs=json.loads((ROOT/'tests/library_examples.json').read_text());result={}
 for lang,idx in [('pt-BR',0),('en',1)]:
  other='en'if idx==0 else'pt-BR'
  nav=lambda name:'[Português](../pt-BR/'+name+'.md) · [English](../en/'+name+'.md)\n\n'
  text=nav('api')+('# Referência da API\n\n'if idx==0 else'# API reference\n\n')
  text+=('Catálogo gerado das fontes públicas dos quatro crates, incluindo declarações condicionais. As assinaturas preservam os nomes e tipos Rust. Leia o contrato do tipo e os guias para unidades, propriedade, erros e suporte por plataforma. Referências completas de código preservam atributos `cfg`, variantes e detalhes de segurança.\n\n'if idx==0 else'Catalog generated from public sources of all four crates, including conditional declarations. Signatures retain Rust names and types. Read type contracts and guides for units, ownership, errors and platform support. Full source references preserve `cfg` attributes, variants and safety details.\n\n')
  text+=('As traits públicas também expõem os métodos sem a palavra `pub` mostrados nos seus blocos. Tipos gerados por macros, como os marcadores de modo, estão descritos no guia gráfico e na referência HTML.\n\n'if idx==0 else'Public traits also expose the methods without a `pub` keyword shown inside their blocks. Macro-generated types, including mode markers, are described in the graphics guide and HTML reference.\n\n')
  for crate in CRATES:
   text+='## '+crate+'\n\n'
   for path in sorted((ROOT/'crates'/crate/'src').rglob('*.rs')):
    if path.relative_to(ROOT).as_posix()=='crates/coco-runtime/src/os9/basic09.rs':
     # Keep the legacy math reference independent of separately maintained
     # BASIC09 extensions; its source remains the authoritative API contract.
     text+='### src/os9/basic09.rs\n\n'
     text+=('[API BASIC09 REAL e contratos na fonte](../../crates/coco-runtime/src/os9/basic09.rs). Este módulo de matemática é mantido separadamente das bibliotecas de vídeo, gráficos e console.\n\n'if idx==0 else'[BASIC09 REAL API and source contracts](../../crates/coco-runtime/src/os9/basic09.rs). This math module is maintained separately from the video, graphics and console libraries.\n\n')
     continue
    source=path.read_text();items=list(public_items(source))
    if not items:continue
    rel=path.relative_to(ROOT);text+='### '+str(path.relative_to(ROOT/'crates'/crate))+'\n\n'
    for name,line,sig,docs in items:
     text+='#### `'+name+'`\n\n'
     if docs:text+=docs+'\n\n'
     text+='```rust\n'+sig+'\n```\n\n'+('[Fonte'if idx==0 else'[Source')+'](../../'+str(rel)+'#L'+str(line)+')\n\n'
  result[ROOT/'docs'/lang/'api.md']=text.rstrip()+'\n'
  text=nav('examples')+('# Programas Rust completos\n\n'if idx==0 else'# Complete Rust programs\n\n')
  text+=('Cada seção inclui o manifesto e o código real. Os trechos são gerados a partir dos arquivos vinculados, não mantidos como uma segunda implementação. O sucesso é retorno zero; códigos não zero identificam a etapa que falhou. Build e execução têm registros separados.\n\n'if idx==0 else'Each section includes the actual manifest and source. Snippets are generated from linked files, not maintained as a second implementation. Success returns zero; nonzero codes identify the failed step. Builds and executions have separate records.\n\n')
  for spec in specs:
   name=spec['id'];manifest=ROOT/spec['manifest'];source=ROOT/spec['source']
   text+='## '+name+'\n\n'+DESCRIPTIONS[name][idx]+'\n\n'
   text+=('Alvos: 'if idx==0 else'Targets: ')+', '.join(spec['targets'])+'. '
   text+=('Interativo: pressione uma tecla.\n\n'if idx==0 else'Interactive: press a key.\n\n')if spec['interactive']else('Sem entrada interativa.\n\n'if idx==0 else'No interactive input.\n\n')
   text+='[Cargo.toml](../../'+spec['manifest']+') · [Rust](../../'+spec['source']+')\n\n'
   text+='```toml\n'+manifest.read_text().strip()+'\n```\n\n```rust\n'+source.read_text().strip()+'\n```\n\n```sh\n'
   for target in spec['targets']:
    text+='python3 tools/cargo_coco.py --manifest-path '+spec['manifest']+' --target '+target+' --release'
    if spec.get('all_ram'):text+=' --all-ram'
    if spec['console_buffer']:text+=' --console-buffer'
    if target=='os9':text+=' --features os9-level2'
    text+=' --output build/example-'+name+'-'+target+'\n'
   text+='```\n\n'
  text+=('## Viewer com panning\n\n'if idx==0 else'## Panning viewer\n\n')
  text+=('[Programa](../../examples/console-demo/src/lib.rs) e [manifesto](../../examples/console-demo/Cargo.toml). Use as quatro setas ou H/J/K/L para mover a janela, W para quebra de palavras, C para cores, S para fonte e Q para sair. A janela centralizada usa moldura fixa, texto retido sem cópia, cache e kernel de glifos 6809. Oferece VDG, PMODE 2/3/4 e SG8/12/24. Fontes 3×5 são maiúsculas; somente 5×7 permite minúsculas e negrito. Sublinhado contínuo e tracejado são distintos. Veja [o guia do demo](../../examples/console-demo/README.md).\n\n'if idx==0 else'[Program](../../examples/console-demo/src/lib.rs) and [manifest](../../examples/console-demo/Cargo.toml). Use the four arrows or H/J/K/L to pan, W to wrap, C for colors, S for fonts and Q to quit. The centered window has a fixed frame, borrowed retained text, a cache and a 6809 glyph kernel. It offers VDG, PMODE 2/3/4 and SG8/12/24. The 3×5 fonts are uppercase; only 5×7 supports lowercase and bold. Solid and dashed underline are distinct. See [the demo guide](../../examples/console-demo/README.md).\n\n')
  text+='```sh\npython3 tools/cargo_coco.py --manifest-path examples/console-demo/Cargo.toml --target decb --release --console-buffer --output build/viewer-native32\npython3 tools/cargo_coco.py --manifest-path examples/console-demo/Cargo.toml --target decb --release --console-buffer --features pmode4 --output build/viewer32\npython3 tools/cargo_coco.py --manifest-path examples/console-demo/Cargo.toml --target decb --release --console-buffer --features columns40 --output build/viewer40\npython3 tools/cargo_coco.py --manifest-path examples/console-demo/Cargo.toml --target decb --release --console-buffer --features columns42 --output build/viewer42\npython3 tools/cargo_coco.py --manifest-path examples/console-demo/Cargo.toml --target decb --release --console-buffer --features columns51 --output build/viewer51\n```\n'
  result[ROOT/'docs'/lang/'examples.md']=text
 return result

def main():
 p=argparse.ArgumentParser(__doc__);p.add_argument('--check',action='store_true');p.add_argument('--html',action='store_true');p.add_argument('--output',type=Path,default=ROOT/'build/library-docs');a=p.parse_args()
 for path,text in rendered().items():
  if a.check:
   if not path.exists()or path.read_text()!=text:raise SystemExit('stale generated documentation: '+str(path))
  else:path.parent.mkdir(parents=True,exist_ok=True);path.write_text(text)
 if a.html:
  out=a.output.resolve();out.mkdir(parents=True,exist_ok=True)
  env=dict(os.environ,CARGO_HOME=str(ROOT/'.tools/cargo'),RUSTC=str(ROOT/'.tools/bootstrap/bin/rustc'),RUSTDOC=str(ROOT/'.tools/bootstrap/bin/rustdoc'),
   CARGO_TARGET_DIR=str(out/'target'),RUSTFLAGS='-Aunexpected_cfgs -Adeprecated',RUSTDOCFLAGS='-Aunexpected_cfgs -Adeprecated -D rustdoc::broken_intra_doc_links')
  for crate in CRATES:
   args=[str(ROOT/'.tools/bootstrap/bin/cargo'),'doc','--offline','--no-deps','--manifest-path',str(ROOT/'crates'/crate/'Cargo.toml')]
   if crate=='coco-runtime':args+=['--features','swap']
   if crate=='coco-graphics':args+=['--features','fonts,embedded-graphics']
   if crate=='coco-console':args+=['--features','fonts']
   with (out/(crate+'.log')).open('w')as log:subprocess.run(args,cwd=ROOT,env=env,check=True,stdout=log,stderr=subprocess.STDOUT)
  # README links are relative to each crate in the source tree. Keep those
  # links useful when browsing this repository's offline rustdoc output too.
  for crate in CRATES:
   page=out/'target/doc'/crate.replace('-','_')/'index.html'
   if page.exists():
    prefix=Path(os.path.relpath(ROOT/'docs',page.parent)).as_posix()+'/'
    page.write_text(page.read_text().replace('href="../../docs/','href="'+prefix))
 print('PASS: bilingual API and complete example documentation')
if __name__=='__main__':main()
