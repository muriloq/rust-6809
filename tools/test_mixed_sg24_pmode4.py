#!/usr/bin/env python3
"""Verify mixed-mode bytes, 64 successive raster fields, Q and BASIC restoration."""
import argparse,json,hashlib,os
from pathlib import Path
from coco import CoCo
from smoke import symbols
from bench_measure import monitor,ticks,delta_cycles
from std_disk_gate import prepare,release
from ebdt_disk import read_files
ROOT=Path(__file__).resolve().parents[1]
TEXT=["Você está diante de uma caverna escura.","Há goblins lá dentro. A aventura começa!","Imagem SG24 + texto PMODE 4/40 colunas.","Q: voltar ao BASIC"]
def main():
 p=argparse.ArgumentParser(__doc__);p.add_argument('--build',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--storage',choices=['decb','hdbdos-floppy'],default='decb');a=p.parse_args();build=a.build.resolve();out=a.output.resolve();out.mkdir(parents=True,exist_ok=False);disk=(build/'test.dsk').read_bytes();files=read_files(disk);(out/'test.dsk').write_bytes(prepare(disk));labels=symbols(build/'program.map');os.environ['XROAR']=str(ROOT/'.tools/xroar-input/bin/xroar');rom=None
 if a.storage=='hdbdos-floppy':
  from hdbdos import firmware
  rom=firmware(out/'firmware',base=0xff70)
 with CoCo(out/'test.dsk',out/'xroar.log',a.storage,pseudo_regs=True,firmware_rom=rom)as m:
  r=m.remote;r.sock.settimeout(60);release(r);r.until(labels['coco_main']);entry=r.registers();ret=int.from_bytes(r.read(entry['s'],2),'big');irq=r.read(0x10c,3);ca=r.read(0xff01,1)[0]&63;cb=r.read(0xff03,1)[0]&63;pia=r.read(0xff22,1);first=int.from_bytes(r.read(0x19,2),'big');last=int.from_bytes(r.read(0x1b,2),'big');basic=r.read(first,last-first)
  r.until(labels['mixed_after_sg']);actual=r.read(0xe00,6144);font=next(value for key,value in labels.items()if key.endswith('FONT_5X7'));expected=bytearray(files['SCENE.BIN']['data'][5:-5]);expected[4608:]=b'\xff'*1536
  for line,text in enumerate(TEXT):
   for column,char in enumerate(text[:40]):
    glyph=r.read(font+(ord(char)-32)*7,7)
    for y,bits in enumerate(glyph):
     for x in range(5):
      if bits&(128>>x):px=8+column*6+x;py=148+line*10+y;expected[py*32+px//8]&=~(128>>(px&7))
  assert actual==expected,'combined framebuffer mismatch';(out/'frame.bin').write_bytes(actual)
  rows=[]
  for index in range(64):
   r.until(labels['mixed_after_pmode']);pm=ticks(r);assert r.read(0xff22,1)[0]&0xf8==0xf0
   r.until(labels['mixed_after_sg']);sg=ticks(r);regs=r.registers();assert regs['dp']==255 and regs['cc']&0x50==0x50;assert regs['sam']&7==6 and(regs['sam']>>3)&127==7;assert r.read(0xff22,1)[0]&0xf8==0
   rows.append(dict(pmode_ticks=pm,sg24_ticks=sg))
  intervals=[delta_cycles(rows[i-1]['pmode_ticks'],rows[i]['pmode_ticks'])for i in range(1,len(rows))];assert all(abs(c-262*57)<=14 for c in intervals),intervals
  assert r.read(0xe00,6144)==actual,'display loop modified the picture/text'
  monitor(r,'input key 81 1');r.until(ret);returned=r.registers();monitor(r,'input reset');assert returned['x']==0 and returned['s']==entry['s']+2 and returned['dp']==entry['dp'];assert r.read(0x10c,3)==irq and r.read(first,last-first)==basic;assert r.read(0xff01,1)[0]&63==ca and r.read(0xff03,1)[0]&63==cb and r.read(0xff22,1)==pia
  assert r.command('Z2,3e10,1')=='OK';assert r.command('c')=='S05'and r.read(0x3e10,1)==b'B';assert r.registers()['sam']&7==0 and(r.registers()['sam']>>3)&127==2
 report=dict(status='PASS',storage=a.storage,framebuffer_exact=True,picture_unchanged=True,fields=64,ntsc_period_cycles=262*57,measured_period_min=min(intervals),measured_period_max=max(intervals),physical_q=True,returned_to_basic=True,registers_and_pia_restored=True,disk_sha256=hashlib.sha256(disk).hexdigest(),events=rows);(out/'summary.json').write_text(json.dumps(report,indent=2)+'\n');print(out/'summary.json')
if __name__=='__main__':main()
