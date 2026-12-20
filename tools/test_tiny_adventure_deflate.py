#!/usr/bin/env python3
"""Check the actual C decoder against Python zlib and bounded output guards."""
import argparse,ctypes,hashlib,json,random,subprocess,zlib
from pathlib import Path
from ebdt_disk import read_files
ROOT=Path(__file__).resolve().parents[1]
class Packet(ctypes.Structure):
 _fields_=[('source',ctypes.c_void_p),('size',ctypes.c_uint16),('tail',ctypes.c_void_p),('tail_size',ctypes.c_uint16),('output',ctypes.c_void_p),('capacity',ctypes.c_uint16)]
def main():
 p=argparse.ArgumentParser(__doc__);p.add_argument('--disk',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();a.output.mkdir(parents=True,exist_ok=False)
 library=a.output/'inflate.so';subprocess.run(['cc','-O2','-shared','-fPIC','-fsanitize=undefined','-fno-sanitize-recover=all',str(ROOT/'ports/tiny-adventure/inflate.c'),'-o',str(library)],check=True)
 decoder=ctypes.CDLL(str(library.resolve())).tiny_inflate;decoder.argtypes=[ctypes.POINTER(Packet)];decoder.restype=ctypes.c_int;checks=0;rejects=0
 def decode(packed,capacity,split):
  nonlocal checks,rejects
  guard=16;source=ctypes.create_string_buffer(packed);out=ctypes.create_string_buffer(b'\xa5'*(capacity+2*guard),capacity+2*guard);address=ctypes.addressof(source)
  result=decoder(ctypes.byref(Packet(address,split,address+split,len(packed)-split,ctypes.addressof(out)+guard,capacity)))
  assert out.raw[:guard]==out.raw[-guard:]==b'\xa5'*guard,'output bounds violated';checks+=1;rejects+=result!=0
  return result,bytes(out.raw[guard:guard+capacity])
 cases=[]
 for name,item in read_files(a.disk.read_bytes()).items():
  if name.endswith('.SGZ'):
   data=item['data'];assert int.from_bytes(data[:2],'big')==len(data)-2;cases.append((data[2:],zlib.decompress(data[2:],-15)))
  elif name.endswith('.SG'):
   data=item['data'];c=zlib.compressobj(9,zlib.DEFLATED,-15);cases.append((c.compress(data)+c.flush(),data))
 assert len(cases)==16
 rng=random.Random(6809)
 for size in [0,1,2,127,256,1024,4608]:
  for data in [bytes(size),bytes(rng.randrange(256)for _ in range(size)),(b'Ola, Crustaceos! '*300)[:size]]:
   for level,strategy in [(0,zlib.Z_DEFAULT_STRATEGY),(9,zlib.Z_FIXED),(9,zlib.Z_DEFAULT_STRATEGY)]:
    c=zlib.compressobj(level,zlib.DEFLATED,-15,8,strategy);cases.append((c.compress(data)+c.flush(),data))
 for packed,data in cases:
  for split in {0,1,len(packed)//2,min(1536,len(packed)),len(packed)}:
   if split<=len(packed):assert decode(packed,len(data),split)==(0,data)
  assert decode(packed+b'\0',len(data),min(1536,len(packed)))[0]!=0
  if data:assert decode(packed,len(data)-1,min(1536,len(packed)))[0]!=0
  for end in sorted({0,len(packed)-1,len(packed)//2}):
   assert decode(packed[:end],len(data),min(1536,end))[0]!=0
 for packed,data in cases[:16]:
  for _ in range(80):
   damaged=bytearray(packed);damaged[rng.randrange(len(damaged))]^=1<<rng.randrange(8);damaged=bytes(damaged)
   result,actual=decode(damaged,len(data),min(1536,len(damaged)))
   if result==0:assert zlib.decompress(damaged,-15)==actual
 assert decode(b'\x07',4608,1)[0]!=0 # reserved BTYPE
 report=dict(status='PASS',checks=checks,rejections=rejects,stored_fixed_dynamic=True,two_input_fragments=True,output_guards=True,undefined_behavior_sanitizer=True,decoder_sha256=hashlib.sha256((ROOT/'ports/tiny-adventure/inflate.c').read_bytes()).hexdigest(),asm_sha256=hashlib.sha256((ROOT/'ports/tiny-adventure/inflate.S').read_bytes()).hexdigest());(a.output/'summary.json').write_text(json.dumps(report,indent=2)+'\n');print(report)
if __name__=='__main__':main()
