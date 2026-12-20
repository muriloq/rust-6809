#!/usr/bin/env python3
"""Exercise the linked 16-bit C decoder directly on the emulated 6809."""
import argparse,hashlib,json,os,zlib
from pathlib import Path
from coco import CoCo
from smoke import symbols
from std_disk_gate import prepare,release
from ebdt_disk import read_files
ROOT=Path(__file__).resolve().parents[1]
def main():
 p=argparse.ArgumentParser(__doc__);p.add_argument('--build',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=False);disk=(a.build/'test.dsk').read_bytes();(out/'test.dsk').write_bytes(prepare(disk));labels=symbols(a.build/'program.map');os.environ['XROAR']=str(ROOT/'.tools/xroar-input/bin/xroar')
 data=read_files(disk)['SC02.SGZ']['data'][2:];picture=zlib.decompress(data,-15);cases=[('dynamic',data,picture,len(picture),True)]
 for level,strategy,name,original in [(0,zlib.Z_DEFAULT_STRATEGY,'stored',b'Hello, Crustaceos!'),(9,zlib.Z_FIXED,'fixed-overlap',b'A'*4608)]:
  c=zlib.compressobj(level,zlib.DEFLATED,-15,8,strategy);cases.append((name,c.compress(original)+c.flush(),original,len(original),True))
 cases.extend([('truncated',data[:-1],b'',4608,False),('reserved-type',b'\x07',b'',4608,False),('bad-distance',b'\x03\x02',b'',4608,False),('overflow',data,b'',4607,False),('trailing',data+b'\0',b'',4608,False)]);events=[]
 with CoCo(out/'test.dsk',out/'xroar.log','decb',pseudo_regs=True)as machine:
  r=machine.remote;r.sock.settimeout(60);release(r);r.until(labels['tiny_game_run'])
  def write(address,data):
   for at in range(0,len(data),256):r.write(address+at,data[at:at+256])
  for name,packed,expected,capacity,ok in cases:
   assert len(packed)<1536
   for split in sorted({0,len(packed)//2,len(packed)}):
    write(0x2800,packed);write(0x0df0,b'\xa5'*(capacity+32));write(0x2e00,b'\xa5'*32);write(0x2620,b'\x12\x20\xfe');write(0x37dc,b'\x26\x20')
    packet=[0x2800,split,0x2800+split,len(packed)-split,0xe00,capacity];write(0x2600,b''.join(n.to_bytes(2,'big')for n in packet))
    for key,value in [('cc',0x50),('dp',0x3f),('s',0x37dc),('x',0x2600),('pc',labels['tiny_inflate'])]:r.set_register(key,value)
    r.until(0x2620);regs=r.registers();assert (regs['x']==0)==ok,(name,split,regs);assert regs['s']==0x37de
    assert r.read(0xdf0,16)==r.read(0xe00+capacity,16)==b'\xa5'*16,(name,'output guard');assert r.read(0x2e00,32)==b'\xa5'*32,(name,'stack guard')
    if ok:assert r.read(0xe00,capacity)==expected,(name,'output bytes')
    events.append(dict(case=name,split=split,status='PASS'))
 report=dict(status='PASS',target='mc6809',unsigned_int_bits=16,output_guards=True,stack_guard=True,checks=len(events),disk_sha256=hashlib.sha256(disk).hexdigest(),events=events);(out/'summary.json').write_text(json.dumps(report,indent=2)+'\n');print(report)
if __name__=='__main__':main()
