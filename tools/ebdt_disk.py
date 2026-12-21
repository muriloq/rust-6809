"""RS-DOS disk writer/reader reused from EBDT CoCo.port.cas_to_dsk.
Source revision: 629819e6fabc2e5091dc02f315d3b122c7bbabfe.
The writer and geometry retain the original implementation. The regression
reader additionally validates raw zero-length (C0) files.
"""
import struct
TRACKS,SECTORS,SECTOR_SIZE,GRANULE_SIZE=35,18,256,2304

def offset(track,sector):return (track*SECTORS+sector-1)*SECTOR_SIZE

def granule_offset(granule):
 track=granule//2
 if track>=17:track+=1
 return offset(track,1+(granule&1)*9)

def disk_image(files, *, boot_track=None):
 image=bytearray(b'\xff'*(TRACKS*SECTORS*SECTOR_SIZE));fat=offset(17,2);directory=offset(17,3);next_granule=0
 capacity=68
 if boot_track is not None:
  if not boot_track.startswith(b'OS') or len(boot_track)>2*GRANULE_SIZE:
   raise ValueError('invalid Disk BASIC boot track')
  capacity-=2
  boot=boot_track.ljust(2*GRANULE_SIZE,b'\0')
  files=[*files,('BOOT.SYS',1,0,boot)]
 for index,(filename,kind,ascii_flag,data) in enumerate(files):
  name,extension=filename.upper().split('.');assert 1<=len(name)<=8 and len(extension)<=3 and data
  if boot_track is not None and index==len(files)-1:
   next_granule=capacity
   capacity=68
  count=(len(data)+GRANULE_SIZE-1)//GRANULE_SIZE
  if next_granule+count>capacity:raise ValueError('disk files exceed available granules')
  first=next_granule
  for part in range(count):
   granule=next_granule;next_granule+=1;chunk=data[part*GRANULE_SIZE:(part+1)*GRANULE_SIZE];start=granule_offset(granule)
   image[start:start+len(chunk)]=chunk
   image[fat+granule]=granule+1 if part+1<count else 0xc0+(len(chunk)+255)//256
  entry=bytearray(32);entry[:8]=name.ljust(8).encode('ascii');entry[8:11]=extension.ljust(3).encode('ascii');entry[11:14]=bytes([kind,ascii_flag,first]);entry[14:16]=struct.pack('>H',(len(data)-1)%256+1)
  image[directory+index*32:directory+(index+1)*32]=entry
 return bytes(image)

def read_files(image):
 """Read directory/FAT chains back, checking bounds, cycles and allocation."""
 assert len(image)==161280;fat=image[offset(17,2):offset(17,2)+68];result={};allocated=set()
 for i in range(72):
  entry=image[offset(17,3)+32*i:offset(17,3)+32*(i+1)]
  if entry[0]==255:break
  if entry[0]==0:continue
  name=entry[:8].decode().rstrip()+'.'+entry[8:11].decode().rstrip();g=entry[13];chunks=[];chain=[]
  while True:
   assert g<68 and g not in allocated;allocated.add(g);chain.append(g);start=granule_offset(g);value=fat[g]
   if value<68:chunks.append(image[start:start+2304]);g=value;continue
   last_bytes=int.from_bytes(entry[14:16],'big')
   # Raw empty files use a zero-sector final granule (C0), unlike LOADM files.
   if value==0xc0:assert last_bytes==0;length=0
   else:
    assert 0xc1<=value<=0xc9 and 1<=last_bytes<=256
    length=(value-0xc1)*256+last_bytes
   chunks.append(image[start:start+length]);break
  result[name]={'type':entry[11],'ascii':entry[12],'data':b''.join(chunks),'granules':chain}
 assert allocated=={i for i,x in enumerate(fat) if x!=255};return result
