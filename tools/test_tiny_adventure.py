#!/usr/bin/env python3
"""Execute the full csv crate probe and Tiny Adventure through real Disk BASIC/HDB-DOS I/O."""
import argparse,hashlib,json,os,shutil
from pathlib import Path
from coco import CoCo
from smoke import symbols
from std_disk_gate import prepare,release
from ebdt_disk import disk_image,read_files
ROOT=Path(__file__).resolve().parents[1]
def run(build,out,inputs,required,story=None,storage='decb'):
 out.mkdir(parents=True,exist_ok=False);disk=(build/'test.dsk').read_bytes()
 if story:
  files=read_files(disk);disk=disk_image([(n,f['type'],f['ascii'],f['data'])for n,f in files.items()if n!='STORY.CSV']+[('STORY.CSV',1,0,story.read_bytes())]);assert read_files(disk)['STORY.CSV']['data']==story.read_bytes()
 (out/'demo.dsk').write_bytes(disk);(out/'test.dsk').write_bytes(prepare(disk));labels=symbols(build/'program.map');rom=None
 artifact=out/'test.dsk'
 if storage in ['hdbdos-floppy','hdbdos']:
  from hdbdos import firmware,ide_image
  rom=firmware(out/'firmware',base=0xff50 if storage=='hdbdos'else 0xff70)
  if storage=='hdbdos':
   artifact=out/'miniide.img';artifact.write_bytes(ide_image({0:(out/'test.dsk').read_bytes()}))
 with CoCo(artifact,out/'xroar.log',storage,pseudo_regs=True,input_text=inputs,firmware_rom=rom)as machine:
  r=machine.remote;r.sock.settimeout(90);release(r);r.until(labels['std_banked_start']);entry=r.registers();outch=int.from_bytes(r.read(0xa002,2),'big');r.breakpoint(outch);r.breakpoint(labels['std_banked_resume']);transcript=bytearray()
  for _ in range(50000):
   signal=r.command('c');regs=r.registers();assert signal=='S05'
   if regs['pc']==labels['std_banked_resume']:break
   assert regs['pc']==outch
   if not regs['sam']&0x8000:transcript.append(regs['a'])
  else:raise AssertionError('output/step budget exceeded')
  r.breakpoint(outch,False);r.breakpoint(labels['std_banked_resume'],False)
  (out/'state.json').write_text(json.dumps(dict(entry=entry,returned=regs,exit_status=int.from_bytes(r.read(labels['coco_exit_status'],2),'big')),indent=2))
  (out/'transcript.txt').write_bytes(transcript)
  assert regs['s']==entry['s'] and regs['dp']==entry['dp'];assert int.from_bytes(r.read(labels['coco_exit_status'],2),'big')==0
  assert r.command('Z2,3e10,1')=='OK';assert r.command('c')=='S05'and r.read(0x3e10,1)==b'B';assert not r.registers()['sam']&0x8000
 text=transcript.decode('latin1').replace('\r','\n');(out/'transcript.txt').write_text(text)
 for phrase in required:assert phrase.upper()in text.upper(),(phrase,text[-900:])
 report=dict(status='PASS',storage=storage,returned_to_basic=True,exit_status=0,output_characters=len(transcript),disk_sha256=hashlib.sha256(disk).hexdigest());(out/'summary.json').write_text(json.dumps(report,indent=2)+'\n');print(out.name,'PASS',flush=True);return report

def main():
 p=argparse.ArgumentParser(__doc__);p.add_argument('--game',type=Path,required=True);p.add_argument('--probe',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--storage',choices=['decb','hdbdos-floppy','hdbdos'],default='decb');p.add_argument('--publish',action='store_true');a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=False);os.environ['XROAR']=str(ROOT/'.tools/xroar-input/bin/xroar')
 reports={};reports['csv']=run(a.probe.resolve(),out/'csv','',['CSV 1.4 OK'],storage=a.storage)
 from test_tiny_adventure_graphics import run as graphics
 routes=[('quit',[]),('pit',[('0','ENTRY'),('0','DROP')]),('vault',[('0','ENTRY'),('1','BACKPACK'),('0','LIGHT'),('1','RIGHT'),('0','HAPPEN'),('2','STONE'),('0','CORPSE'),('0','VAULT')]),('left',[('0','ENTRY'),('1','BACKPACK'),('0','LIGHT'),('0','LEFT')]),('bomb',[('0','ENTRY'),('1','BACKPACK'),('0','LIGHT'),('1','RIGHT'),('1','EXAMINE'),('0','BOMB')]),('dagger',[('0','ENTRY'),('1','BACKPACK'),('0','LIGHT'),('1','RIGHT'),('1','EXAMINE'),('1','DAGGER'),('0','REVIEW'),('0','HAPPEN'),('0','PUNCH'),('0','TACKLE'),('0','STONE'),('0','CORPSE'),('0','VAULT')])]
 combined=a.game.resolve().parent/'test.dsk'
 for language in ['en','pt-BR']:
  for name,route in routes:
   key=language+'-'+name
   reports[key]=graphics(a.game.resolve(),out/key,route,a.storage,language)
 from test_tiny_adventure_graphics import scenes_from_csv
 expected=set(scenes_from_csv(read_files((a.game/'test.dsk').read_bytes())['STORY.CSV']['data']))
 for language in ['en','pt-BR']:
  covered={event['tag']for name,report in reports.items()if name.startswith(language+'-')for event in report['events']}
  assert expected<=covered,('unvisited situations',language,expected-covered)
 (out/'summary.json').write_text(json.dumps(dict(status='PASS',checks=reports),indent=2)+'\n')
 if a.publish:
  shutil.copyfile(combined if combined.exists()else out/'pt-BR-vault/demo.dsk',ROOT/'build/tiny-adventure-coco.dsk');shutil.copyfile(out/'csv/demo.dsk',ROOT/'build/csv-compat-coco.dsk')
if __name__=='__main__':main()
