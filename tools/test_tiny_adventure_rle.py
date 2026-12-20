#!/usr/bin/env python3
"""PackBits round trips and guarded native 6809 decoding, including bad inputs."""
import argparse,hashlib,json,os,random
from pathlib import Path
from ebdt_disk import read_files
from tiny_adventure_images import RLE_HEAD,packbits_encode,packbits_decode,decode_image
from smoke import symbols
from coco import CoCo
from std_disk_gate import prepare,release
from bench_measure import ticks,delta_cycles
ROOT=Path(__file__).resolve().parents[1]
def main():
 p=argparse.ArgumentParser(__doc__);p.add_argument('--build',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=False);disk=(a.build/'test.dsk').read_bytes();labels=symbols(a.build/'program.map');cases=[];host_checks=0
 for name,f in read_files(disk).items():
  if name.endswith('.RLE'):
   raw=decode_image(f['data'],'rle');packed=f['data'][2:];cases.append((name,packed,raw,len(raw),True))
 assert len(cases)==16
 rng=random.Random(6809)
 for size in [0,1,2,3,4,127,128,129,255,256,1024,4608]:
  for raw in [bytes(size),bytes(i%256 for i in range(size)),bytes(rng.randrange(256)for _ in range(size)),(b'AAABBAAB'*600)[:size]]:
   packed=packbits_encode(raw);assert packbits_decode(packed,len(raw))==raw;host_checks+=1
   if size in [0,1,128,129,4608]:cases.append(('generated',packed,raw,size,True))
 cases.extend([('literal128',b'\x7f'+bytes(range(128)),bytes(range(128)),128,True),('run128',b'\x81Z',b'Z'*128,128,True),('trailing-nop',b'\x00A\x80\x80',b'A',1,True),('only-nop',b'\x80'*3,b'',0,True)])
 cases.extend([('truncated-literal',b'\x01A',b'',2,False),('truncated-run',b'\xff',b'',2,False),('literal-overflow',b'\x00A',b'',0,False),('run-overflow',b'\x81Z',b'',127,False),('short-output',b'\x00A',b'',2,False),('trailing-data',b'\x00A\x00B',b'',1,False),('missing-output',b'\x80'*3,b'',1,False)])
 for _,packed,raw,capacity,ok in cases:
  try:decoded=packbits_decode(packed,capacity);valid=True
  except ValueError:valid=False;decoded=None
  assert valid==ok
  if ok:assert decoded==raw
  host_checks+=1
 # Mutations are judged independently by the Python bounds-checked oracle.
 for _,packed,raw,capacity,_ in cases[:16]:
  for _ in range(2):
   changed=bytearray(packed);changed[rng.randrange(len(changed))]^=1<<rng.randrange(8);changed=bytes(changed)
   try:expected=packbits_decode(changed,capacity);ok=True
   except ValueError:expected=b'';ok=False
   cases.append(('mutated',changed,expected,capacity,ok))
 (out/'test.dsk').write_bytes(prepare(disk));os.environ['XROAR']=str(ROOT/'.tools/xroar-input/bin/xroar');events=[]
 with CoCo(out/'test.dsk',out/'xroar.log','decb',pseudo_regs=True)as machine:
  r=machine.remote;r.sock.settimeout(90);release(r);r.until(labels['tiny_game_run']);assert not 0x8000<=labels['tiny_rle']<0x9400
  def write(address,data):
   for at in range(0,len(data),256):r.write(address+at,data[at:at+256])
  for name,packed,expected,capacity,ok in cases:
   for split in sorted({0,min(1,len(packed)),len(packed)//2,min(RLE_HEAD,len(packed)),len(packed)}):
    write(0x8000,packed);write(0xdf0,b'\xa5'*(capacity+32));write(0x2e00,b'\xa5'*32);write(0x2620,b'\x12\x20\xfe');write(0x37dc,b'\x26\x20')
    packet=[0x8000,split,0x8000+split,len(packed)-split,0xe00,capacity];write(0x2600,b''.join(n.to_bytes(2,'big')for n in packet))
    for key,value in [('cc',0x50),('dp',0x3f),('s',0x37dc),('x',0x2600),('y',0x1234),('u',0x5678),('pc',labels['tiny_rle'])]:r.set_register(key,value)
    before=ticks(r);r.until(0x2620);cycles=delta_cycles(before,ticks(r));regs=r.registers();assert regs['x']==(0 if ok else 65535),(name,split,regs);assert regs['s']==0x37de and regs['dp']==0x3f and regs['y']==0x1234 and regs['u']==0x5678
    assert r.read(0xdf0,16)==r.read(0xe00+capacity,16)==r.read(0x2e00,16)==b'\xa5'*16,(name,'guard')
    if ok:assert r.read(0xe00,capacity)==expected,(name,'pixels')
    events.append(dict(case=name,split=split,ok=ok,capacity=capacity,cycles=cycles,ms=cycles*1000/(14318180/16)))
 report=dict(status='PASS',host_checks=host_checks,native_checks=len(events),bounded_input_output=True,abi_preserved=True,stack_guard=True,disk_sha256=hashlib.sha256(disk).hexdigest(),events=events);(out/'summary.json').write_text(json.dumps(report,indent=2)+'\n');print('PackBits PASS:',host_checks,'host checks,',len(events),'native checks')
if __name__=='__main__':main()
