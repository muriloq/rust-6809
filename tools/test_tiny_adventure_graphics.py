#!/usr/bin/env python3
"""Real-key tests for the mixed SG24/PMODE4 Tiny Adventure game."""
import csv,hashlib,io,json,os,textwrap,zlib
from pathlib import Path
from coco import CoCo
from smoke import symbols
from bench_measure import monitor,ticks,delta_cycles
from std_disk_gate import prepare,release
from ebdt_disk import read_files
from tiny_adventure_images import decode_image,RLE_HEAD,DEFLATE_HEAD
from tiny_adventure_index import index_story
ROOT=Path(__file__).resolve().parents[1]

def decoded_images(files):
 """Keep compressed disk entries and add independently decoded pixel oracles."""
 files=dict(files)
 for name,item in list(files.items()):
  if not name.endswith(('.SGZ','.RLE')):continue
  compression='rle'if name.endswith('.RLE')else'deflate'
  image=decode_image(item['data'],compression)
  files[name.rsplit('.',1)[0]+'.SG']=dict(data=image)
 return files

def scenes_from_csv(data):
 result={};current=None
 for number,row in enumerate(csv.reader(io.StringIO(data.decode('utf8')),delimiter=';'),1):
  if row[0].strip()=='SITUATION':
   current=row[1].strip();result[current]=dict(image=number,text=row[2].strip(),options=[])
  elif row[0].strip()=='OPTION':result[current]['options'].append((row[1].strip(),row[2].strip()))
 return result

def text_rows(lines):
 result=[]
 for line in lines:result.extend(textwrap.wrap(' '.join(line.split()),40,break_on_hyphens=False)or[''])
 return result

def expected_footer(font,lines,top):
 rows=text_rows(lines);top=min(top,max(0,len(rows)-4));out=bytearray(1536)
 for line,text in enumerate(rows[top:top+4]):
  for column,char in enumerate(text):
   for y,bits in enumerate(font[(ord(char)-32)*7:(ord(char)-31)*7]):
    for x in range(5):
     if bits&(128>>x):px=8+column*6+x;py=4+line*10+y;out[py*32+px//8]|=128>>(px&7)
 return bytes(out)

def run(build,out,route,storage='decb',language='en'):
 out.mkdir(parents=True,exist_ok=False);disk=(build/'test.dsk').read_bytes();files=decoded_images(read_files(disk));(out/'demo.dsk').write_bytes(disk);(out/'test.dsk').write_bytes(prepare(disk));labels=symbols(build/'program.map');rom=None
 os.environ['XROAR']=str(ROOT/'.tools/xroar-input/bin/xroar')
 artifact=out/'test.dsk'
 if storage in ['hdbdos-floppy','hdbdos']:
  from hdbdos import firmware,ide_image
  rom=firmware(out/'firmware',base=0xff50 if storage=='hdbdos'else 0xff70)
  if storage=='hdbdos':
   artifact=out/'miniide.img';artifact.write_bytes(ide_image({0:(out/'test.dsk').read_bytes()}))
 story_bytes=files['STORYPT.CSV'if language=='pt-BR'else'STORY.CSV']['data']
 story=scenes_from_csv(story_bytes);events=[];transitions=[];pending_transition=None
 index={entry['tag']:entry for entry in index_story(story_bytes)}if(build.parent/'story-index.json').exists()else None
 csv_reads=[]
 manifest=build.parent/'manifest.json'
 staging_head=json.loads(manifest.read_text())['image_staging_static_bytes']if manifest.exists()else None
 with CoCo(artifact,out/'xroar.log',storage,pseudo_regs=True,firmware_rom=rom)as machine:
  r=machine.remote;r.sock.settimeout(90);release(r);r.until(labels['std_banked_start']);base_entry=r.registers();r.until(labels['tiny_game_run']);entry=r.registers();irq=r.read(0x10c,3);pia=r.read(0xff22,1);ca=r.read(0xff01,1)[0]&63;cb=r.read(0xff03,1)[0]&63;font_address=next(value for name,value in labels.items()if name.endswith('FONT_5X7'));font=r.read(font_address,1568)
  r.breakpoint(labels['alloc::alloc::handle_alloc_error'])
  def tag():return r.read(0x2608,16).split(b'\0')[0].decode('ascii')
  def lines_for(expected):
   if expected=='LANGUAGE':return ['Português / English?','[1] Português','[2] English']
   if expected not in story:return ['Fim da história.'if language=='pt-BR'else'End of the story.','Enter/Q: BASIC']
   data=story[expected];lines=[data['text']]
   for i,(_,text) in enumerate(data['options']):
    lines.append(f'[{i}] {text}')
   return lines
  def ready(expected,override=None):
   nonlocal pending_transition
   r.until(labels['tiny_game_waiting']);
   if pending_transition is not None:
    transitions[-1]['present_ms']=1000*delta_cycles(pending_transition,ticks(r))/(14318180/16);pending_transition=None
   assert tag()==expected,(tag(),expected);regs=r.registers();assert regs['sam']&0x8000 and regs['sam']&7==6 and(regs['sam']>>3)&127==7;assert regs['cc']&0x50==0x40,'IRQ must remain active';assert r.read(0x261d,1)==b'\1';assert r.read(0x400,512)==b'\x80'*512,'redraw screen must be black';assert r.read(0x2629,1)==b'\0','Image decompression failed';assert r.read(0x2e00,32)==b'\xa5'*32,'stack reached the footer shadow'
   image=r.read(0x261a,1)[0]
   if expected in story:assert image==story[expected]['image'],('wrong SITUATION binding',expected,image)
   picture=files[f'SC{image:02}.SG']['data'];actual=r.read(0xe00,6144);assert actual[:4608]==picture,('wrong image/crop',expected,image)
   top=int.from_bytes(r.read(0x2618,2),'big');want=expected_footer(font,override if override is not None else lines_for(expected),top);assert actual[4608:]==want,('footer mismatch',expected,top,next((i for i,(a,b)in enumerate(zip(actual[4608:],want))if a!=b),None))
   event=dict(tag=tag(),image=image,scroll=top,sha256=hashlib.sha256(actual).hexdigest(),stack=regs['s']);events.append(event);(out/'frame.bin').write_bytes(actual);(out/f'frame-{len(events)-1:02}.bin').write_bytes(actual);return actual
  def key(value):
   monitor(r,'input reset');r.until(labels['tiny_raster_after_pmode']);r.until(labels['tiny_game_poll_key']);assert r.read(0x2605,1)==b'\0','release was not scanned'
   # XRoar's Unicode fixture maps '[' to Shift+Down; LF means Enter.
   physical=91 if value==10 else value
   monitor(r,f'input key {physical} 1');r.until(labels['tiny_emit_key']);assert r.registers()['a']==value,('physical key missing',value,r.registers());monitor(r,'input reset')
  def staged(previous,destination):
   nonlocal pending_transition
   r.until(labels['avntr_game::scene']);csv_start=ticks(r);return_pc=int.from_bytes(r.read(r.registers()['s'],2),'big')
   if index is not None:
    # Observe the actual std-backed filesystem calls, not just generated metadata.
    entry=index[destination];r.until(labels['coco_std_seek']);regs=r.registers();fd=regs['x']
    offset=int.from_bytes(r.read(regs['s']+2,4),'big');assert offset==entry['offset'],('CSV seek',destination,offset,entry)
    r.until(labels['coco_std_read']);regs=r.registers();assert regs['x']==fd
    count=int.from_bytes(r.read(regs['s']+4,2),'big');assert count==entry['length'],('CSV read',destination,count,entry)
    csv_reads.append(dict(tag=destination,offset=offset,bytes=count))
   r.until(return_pc);csv_ms=1000*delta_cycles(csv_start,ticks(r))/(14318180/16)
   # Stop before the ONLY front-buffer clear/copy, after CSV/image I/O and
   # text rendering. The old illustration must still be fully intact.
   r.until(labels['tiny_game_transition_ready'])
   old=story[previous]['image'] if previous!='LANGUAGE' else 2
   new=story[destination]['image']
   assert r.read(0xe00,4608)==files[f'SC{old:02}.SG']['data'],('early image replacement',previous,destination)
   assert r.read(0x261a,1)==bytes([old])
   assert r.read(0x261d,1)==b'\0','disk access must suspend the raster'
   stage=next(value for name,value in labels.items()if 'IMAGE_STAGE' in name)
   compression='rle'if f'SC{new:02}.RLE'in files else'deflate'
   packed=files[f'SC{new:02}.'+('RLE'if compression=='rle'else'SGZ')]['data'][2:]
   assert int.from_bytes(r.read(0x262c,2),'big')==len(packed)
   head=min(staging_head or(RLE_HEAD if compression=='rle'else DEFLATE_HEAD),len(packed));tail=int.from_bytes(r.read(0x262a,2),'big')
   assert r.read(stage,head)+r.read(tail,len(packed)-head)==packed
   assert r.registers()['sam']&7==6,'old picture must remain visible during loading'
   pending_transition=ticks(r)
   transitions.append(dict(previous=previous,destination=destination,old_image_preserved=True,new_image_staged=True,staged_format=compression,csv_ms=csv_ms))
  ready('LANGUAGE');key(ord('1'if language=='pt-BR'else'2'));staged('LANGUAGE','BEGINNING');first=ready('BEGINNING');assert r.read(0x261a,1)==bytes([story['BEGINNING']['image']])
  key(ord('9'));assert ready('BEGINNING')==first;key(13);assert ready('BEGINNING')==first
  maximum=max(0,len(text_rows(lines_for('BEGINNING')))-4)
  key(32);paged=ready('BEGINNING');assert int.from_bytes(r.read(0x2618,2),'big')==min(4,maximum)
  key(8);assert ready('BEGINNING')==first,'page up lost text'
  periods=[];last=None
  for _ in range(24):
   r.until(labels['tiny_raster_after_pmode']);clock=ticks(r)
   if last is not None:periods.append(delta_cycles(last,clock))
   last=clock
  assert all(abs(value-14934)<=14 for value in periods),periods
  hs_samples=[]
  if not route:
   for index in range(48):
    r.until(labels['tiny_footer_sync']+1);clock=ticks(r)
    assert r.registers()['y']==48-index,'footer must cover exactly 48 scanlines'
    assert clock%912==128,('HS wake phase drift',index,clock%912)
    if hs_samples:assert delta_cycles(hs_samples[-1],clock)==57,'footer skipped an HS pulse'
    hs_samples.append(clock)
  previous='BEGINNING'
  for choice,destination in route:
   key(ord(choice))
   if destination in story:staged(previous,destination)
   initial=ready(destination);previous=destination
   if destination=='ENTRY':
    key(10);assert ready(destination)!=initial;key(94);assert ready(destination)==initial
   if destination in story:
    maximum=max(0,len(text_rows(lines_for(destination)))-4)
    while int.from_bytes(r.read(0x2618,2),'big')<maximum:key(32);ready(destination)
    while int.from_bytes(r.read(0x2618,2),'big')>0:key(8);ready(destination)
    assert r.read(0xe00,6144)==initial,'scroll round trip changed scene'

  if route:
   if route[-1][1]in ['DROP','LEFT','BOMB']:
    key(13);ready(route[-1][1],["Você morreu :("if language=='pt-BR'else"You're DEAD :(",'Enter/Q: BASIC'])
   key(13)
  else:key(ord('Q'))
  r.until(labels['std_banked_resume']);returned=r.registers();assert r.read(0x400,512)==b'\x60'*512,'BASIC screen must be restored';assert returned['s']==base_entry['s'] and returned['dp']==base_entry['dp'],'stack wrapper did not return';assert r.read(0x10c,3)==irq and r.read(0xff22,1)==pia;assert r.read(0xff01,1)[0]&63==ca and r.read(0xff03,1)[0]&63==cb;assert int.from_bytes(r.read(labels['coco_exit_status'],2),'big')==0
  assert r.command('Z2,3e10,1')=='OK';assert r.command('c')=='S05'and r.read(0x3e10,1)==b'B';assert not r.registers()['sam']&0x8000
 report=dict(status='PASS',storage=storage,language=language,mode='mixed',physical_keyboard=True,immediate_choices=True,footer_pixel_oracle=True,correct_situation_images=True,retained_scroll=True,stack_guard=True,irq_and_pia_restored=True,returned_to_basic=True,measured_period_min=min(periods),measured_period_max=max(periods),events=events,indexed_csv_reads=csv_reads,staged_transitions=transitions,hs_sync_samples=hs_samples,disk_sha256=hashlib.sha256(disk).hexdigest());(out/'summary.json').write_text(json.dumps(report,indent=2)+'\n');print(out.name,'PASS',flush=True);return report
if __name__=='__main__':
 import argparse
 p=argparse.ArgumentParser(__doc__);p.add_argument('--build',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--storage',choices=['decb','hdbdos-floppy','hdbdos'],default='decb');p.add_argument('--language',choices=['en','pt-BR'],default='en');a=p.parse_args();run(a.build.resolve(),a.output.resolve(),[('0','ENTRY'),('0','DROP')],a.storage,a.language)
