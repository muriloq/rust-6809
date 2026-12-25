#!/usr/bin/env python3
"""Build interactive VDG/PMODE/SG console viewers with loadable font sizes."""
import argparse,concurrent.futures,hashlib,json,shutil,struct,subprocess,sys
from collections import defaultdict
from pathlib import Path
from ebdt_disk import disk_image,read_files
from all_ram import stage_gate
from smoke import validate_decb
ROOT=Path(__file__).resolve().parents[1]
MODES=[('native',None),('pmode4','pmode4'),('pmode2','pmode2'),('pmode3','pmode3'),('sg12','sg12'),('sg24','sg24'),('sg8','sg8')]
SIZES=[('native',0,32),('pmode4',8,32),('pmode4',6,40),('pmode4',6,42),('pmode4',4,51),('pmode2',4,32),('pmode2',6,21),('pmode3',4,32),('pmode3',6,21),('sg12',4,16),('sg12',6,10),('sg24',4,16),('sg24',6,10),('sg8',4,6),('sg8',6,3)]
# DATA entries give the mode, width, columns, first disk record and record count.
LOADER=b'10 PCLEAR 8\r20 CLEAR 200,&H4BFF:LOADM "BANK.BIN"\r25 P=0\r30 CLS:POKE &H64F6,90:PRINT "RUST COCO CONSOLE WINDOW"\r40 PRINT "1 VDG 32     2 PM4 32"\r50 PRINT "3 PM4 40     4 PM4 42"\r60 PRINT "5 PM4 51     6 PMODE2"\r70 PRINT "7 PMODE3     8 SG12"\r80 PRINT "9 SG24  10 SG8  0 BASIC"\r90 PRINT "ARROWS PAN W WRAP C COLOR S SIZE"\r100 INPUT "OPTION";N\r110 IF N=0 THEN END\r120 IF N<1 OR N>10 OR N<>INT(N) THEN 100\r130 I=N-1:IF N>6 THEN I=(N-6)*2+5\r140 POKE &H64F1,0:POKE &H64F4,0:POKE &H64F5,0\r150 RESTORE:FOR J=0 TO I:READ M,W,C,L,R:NEXT J\r160 POKE &H64F0,255:POKE &H64F2,W:POKE &H64F3,C\r170 IF P=M THEN 180\r171 LOADM "BANK.BIN"\r172 OPEN "R",#1,"VIEWERS.DAT",256\r173 FIELD #1,255 AS A$,1 AS B$:POKE &H26F2,&H65:POKE &H26F3,0\r174 FOR T=1 TO R:GET #1,L+T\r175 V=VARPTR(A$):POKE &H26F0,PEEK(V+2):POKE &H26F1,PEEK(V+3)\r176 EXEC &H2500\r177 NEXT T:CLOSE #1:P=M\r180 IF W=4 THEN LOADM "F4.BIN"\r185 IF W>=6 THEN LOADM "F6.BIN"\r190 POKE &H64F6,0:EXEC &H6600\r200 IF PEEK(&H64F0)=0 THEN 30\r210 IF PEEK(&H64F0)<>1 THEN PRINT "VIEWER ERROR":END\r220 J=I:IF J=0 THEN I=1\r230 IF J>0 AND J<5 THEN I=J+1:IF I=5 THEN I=1\r240 IF J=5 OR J=6 THEN I=11-J\r250 IF J=7 OR J=8 THEN I=15-J\r260 IF J=9 OR J=10 THEN I=19-J\r270 IF J=11 OR J=12 THEN I=23-J\r275 IF J=13 OR J=14 THEN I=27-J\r280 GOTO 150\r'
def packed_records(data):
 """Pack complete LZ tokens into the BASIC loader's 256-byte records."""
 records=bytearray()
 record=bytearray()
 literal=bytearray()

 def emit(token):
  if len(record)+len(token)>255:
   records.extend(record.ljust(256,b'\0'))
   record.clear()
  record.extend(token)

 def flush():
  while literal:
   available=254-len(record)
   if available<=0:
    records.extend(record.ljust(256,b'\0'))
    record.clear()
    available=254
   count=min(len(literal),available)
   emit(bytes([count])+literal[:count])
   del literal[:count]

 recent=defaultdict(list)
 pos=0
 while pos<len(data):
  best=b''
  end=pos+1
  for start in reversed(recent[data[pos:pos+3]][-64:]):
   distance=pos-start
   short=distance<=256
   maximum=min(66 if short else 67,len(data)-pos)
   length=3
   while length<maximum and data[start+length]==data[pos+length]:
    length+=1
   overhead=2 if short else 3
   if length-overhead>end-pos-len(best) and length>overhead:
    best=(bytes([0x80|(length-3),distance-1]) if short
          else bytes([0xc0|(length-4)])+((-distance)&0xffff).to_bytes(2,'big'))
    end=pos+length
    if length==maximum:break
  if best:
   flush();emit(best)
  else:
   literal.append(data[pos])
   if len(literal)==127:flush()
  for at in range(pos,end):
   recent[data[at:at+3]].append(at)
  pos=end
 flush()
 records.extend(record.ljust(256,b'\0'))
 assert unpack_records(records)==data
 return records

def unpack_records(records):
 """Check the output with the same record and overlap rules as the gate."""
 expanded=bytearray()
 for offset in range(0,len(records),256):
  record=records[offset:offset+256]
  i=0
  while token:=record[i]:
   i+=1
   if token<128:
    expanded.extend(record[i:i+token]);i+=token
   else:
    if token<192:
     distance=record[i]+1;i+=1
     length=(token&63)+3
    else:
     distance=-int.from_bytes(record[i:i+2],'big',signed=True);i+=2
     length=(token&63)+4
    for _ in range(length):expanded.append(expanded[-distance])
 return expanded

def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser(__doc__);p.add_argument('--output',type=Path,default=ROOT/'build/console-viewer-expanded');p.add_argument('--jobs',type=int,default=3);p.add_argument('--reuse-build',action='store_true');a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=a.reuse_build)
 def build(job):
  index,(name,feature)=job;folder=out/name;features='paged-menu'+(','+feature if feature else'');cmd=[sys.executable,'tools/cargo_coco.py','--manifest-path','examples/console-demo/Cargo.toml','--target','decb','--release','--all-ram','--console-menu-pages','--features',features,'--output',str(folder)]
  if not(a.reuse_build and (folder/'test.bin').exists()):
   with (out/(name+'.log')).open('w')as log:subprocess.run(cmd,cwd=ROOT,stdout=log,stderr=log,check=True)
  row=dict(mode=name,number=index+1,features=features,path=str(folder),binary_bytes=(folder/'test.bin').stat().st_size,sha256=sha(folder/'test.bin'))
  print(name,row['binary_bytes'],'bytes',flush=True);return row
 with concurrent.futures.ThreadPoolExecutor(max_workers=a.jobs)as pool:rows=list(pool.map(build,enumerate(MODES)))
 files=[('BANK.BIN',2,0,stage_gate(out,packed=True)),('TEST.BAS',0,255,b'10 RUN "DEMO"\r')]
 viewers=bytearray();records={};numbers={r['mode']:r['number'] for r in rows}
 for row in rows:
  raw=(Path(row['path'])/'test.bin').read_bytes()
  validate_decb(raw,minimum=0x6500,maximum=0xfe00)
  assert int.from_bytes(raw[1:3],'big')==len(raw)-10 and raw[3:5]==b'\x65\x00'
  assert raw[-2:]==b'\x66\x00'
  payload=packed_records(raw[5:-5])
  records[row['mode']]=(len(viewers)//256,len(payload)//256)
  viewers.extend(payload)
 files.append(('VIEWERS.DAT',1,0,bytes(viewers)))
 table=[]
 for i in range(0,len(SIZES),3):
  columns=[value for mode,width,count in SIZES[i:i+3] for value in (numbers[mode],width,count,*records[mode])]
  table.append(f'{300+10*i} DATA '+','.join(map(str,columns))+'\r')
 files.insert(0,('DEMO.BAS',0,255,LOADER+''.join(table).encode()))
 source=next((out/'pmode4').glob('cargo/**/font-4.bin')).parent
 fonts=[]
 assert (source/'font-6.bin').read_bytes() == (source/'font-8.bin').read_bytes()
 for width in [4,6]:
  body=(source/f'font-{width}.bin').read_bytes();assert len(body)==160*(8 if width==4 else 7)
  data=b'\0'+struct.pack('>HH',len(body),0x5a00)+body+b'\xff\0\0\x40\0'
  # Font LOADM must retain the application entry point used by EXEC.
  entry=(out/'pmode4'/'test.bin').read_bytes()[-2:]
  assert all((Path(r['path'])/'test.bin').read_bytes()[-2:]==entry for r in rows)
  data=data[:-2]+entry;files.append((f'F{width}.BIN',2,0,data));fonts.append(dict(width=width,sha256=hashlib.sha256(body).hexdigest()))
 disk=disk_image(files);decoded=read_files(disk)
 for name,_,_,data in files:assert decoded[name]['data']==data,name
 (out/'console-viewer.dsk').write_bytes(disk)
 metadata=dict(status='BUILT',modes=rows,sizes=[dict(index=i,mode=m,width=w,columns=c)for i,(m,w,c)in enumerate(SIZES)],fonts=fonts,disk_sha256=sha(out/'console-viewer.dsk'),memory=dict(diagnostics=0x4c00,glyph_cache=0x4c20,glyph_cache_bytes=3520,font=0x5a00,font_bytes_max=1280,stack_bottom=0x5f00,stack_top=0x64e0,control=0x64f0,basic_minimum=0x3e00,front=0x0e00,back=0x2600),colors='manual C; remap every physical byte including margins without repainting glyphs',font_size='S',glyph_families=dict(small='3x5 uppercase with PT-BR diacritics',large='5x7 lowercase and bold'),native_spacing=dict(right_min=1,gap_below_glyph=1,underline_height=1,bottom=1),underline='continuous; dashed is a separate attribute',wrap_survives_font_change=True,word_wrap='manual W; source anchor and all source text retained',window='centered near one third of the active screen; wrap and pan confined to the two sentences',vsync='bitmap swaps at the falling FS edge with interrupts masked',cache='changed cells only; caller-owned glyph cache and row styles',heap_bytes=0)

 (out/'manifest.json').write_text(json.dumps(metadata,indent=2)+'\n');print(out/'console-viewer.dsk')
if __name__=='__main__':main()
