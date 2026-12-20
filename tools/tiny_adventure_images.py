"""Tiny Adventure image containers: u16be payload length, then PackBits/DEFLATE."""
import zlib
RAW_BYTES=4608
RLE_MAX=RAW_BYTES+(RAW_BYTES+127)//128
DEFLATE_MAX=2560
RLE_HEAD=3072
DEFLATE_HEAD=1024

def packbits_encode(data):
 out=bytearray();at=0
 while at<len(data):
  run=1
  while at+run<len(data)and run<128 and data[at+run]==data[at]:run+=1
  if run>=3:out.extend((257-run,data[at]));at+=run;continue
  start=at;at+=run
  while at<len(data)and at-start<128:
   run=1
   while at+run<len(data)and run<3 and data[at+run]==data[at]:run+=1
   if run>=3:break
   at+=min(run,128-(at-start))
  out.append(at-start-1);out.extend(data[start:at])
 return bytes(out)

def packbits_decode(data,capacity=RAW_BYTES):
 out=bytearray();at=0
 while at<len(data):
  token=data[at];at+=1
  if token==128:continue
  count=token+1 if token<128 else 257-token
  if count>capacity-len(out):raise ValueError('PackBits output overflow')
  if token<128:
   if count>len(data)-at:raise ValueError('Truncated PackBits literal')
   out.extend(data[at:at+count]);at+=count
  else:
   if at==len(data):raise ValueError('Truncated PackBits run')
   out.extend(data[at:at+1]*count);at+=1
 if len(out)!=capacity:raise ValueError('Wrong PackBits output length')
 return bytes(out)

def encode_image(raw,compression='rle'):
 if len(raw) not in (RAW_BYTES,6144):raise ValueError('Expected 4608 cropped or 6144 full-screen pixels')
 rle_limit=len(raw)+(len(raw)+127)//128
 deflate_limit=DEFLATE_MAX if len(raw)==RAW_BYTES else 6144
 if compression=='rle':packed=packbits_encode(raw);assert len(packed)<=rle_limit and packbits_decode(packed,len(raw))==raw
 elif compression=='deflate':
  c=zlib.compressobj(9,zlib.DEFLATED,-15);packed=c.compress(raw)+c.flush()
  if len(packed)>deflate_limit:raise ValueError('DEFLATE image exceeds staging capacity')
 else:raise ValueError('Unknown image compression')
 return len(packed).to_bytes(2,'big')+packed

def decode_image(data,compression,capacity=RAW_BYTES):
 if len(data)<3:raise ValueError('Truncated image container')
 size=int.from_bytes(data[:2],'big');limit=capacity+(capacity+127)//128 if compression=='rle'else(DEFLATE_MAX if capacity==RAW_BYTES else 6144)
 if not 0<size<=limit or size!=len(data)-2:raise ValueError('Invalid image payload size')
 raw=packbits_decode(data[2:],capacity)if compression=='rle'else zlib.decompress(data[2:],-15)
 if len(raw)!=capacity:raise ValueError('Wrong image dimensions')
 return raw
