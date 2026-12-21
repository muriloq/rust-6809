"""Independent native packet/ABI qualification, invoked before the demo owns video RAM."""
from bench_measure import ticks,delta_cycles

def verify(remote,labels,mode):
 kind={'pmode3':1,'pmode4':0,'sg24':3}[mode];unit={0:8,1:4,3:2}[kind]
 original=remote.registers();reports=[]
 keys=[0,1,2,3,'opaque']if kind==1 else[0,1,'mask','opaque']if kind==0 else[0,'opaque']
 for key in keys:
  for align in range(unit):
   for repeat in ([1,2]if kind==1 else[1,4]if kind==3 else[1]):
    stride,rows=3,4;x=unit*2+align;y=7
    source=bytearray((i*83+37)&255 for i in range(stride*rows))
    if kind==3:source=bytearray(128|((i%8)<<4)|[0,5,10,15][i%4]for i in range(stride*rows))
    mask=bytes((i*29+0x73)&255 for i in range(len(source)))if key=='mask'else None
    if mask:source=bytearray(s&~m for s,m in zip(source,mask))
    before=bytearray((i*43+19)&255 for i in range(6144))if kind!=3 else bytearray(128|((i%8)<<4)|[0,5,10,15][i%4]for i in range(6144))
    expected=before.copy()
    for sy in range(rows):
     for sx in range(stride*unit):
      index=sy*stride+sx//unit;b=source[index]
      if kind==3:color=(8|((b>>4)&7))if b&(10 if sx%2==0 else 5)else 0;opaque=color!=0
      else:
       shift=(unit-1-sx%unit)*(8//unit);color=(b>>shift)&((1<<(8//unit))-1)
       opaque=not(mask[index]&(128>>(sx%8)))if mask else color!=key
      if key=='opaque':opaque=True
      if not opaque:continue
      dx=x+sx
      for ry in range(repeat):
       offset=(y+sy*repeat+ry)*32+dx//unit
       if kind==3:
        bits=10 if dx%2==0 else 5
        if color:expected[offset]=128|((color&7)<<4)|(expected[offset]&15)|bits
        else:
         remaining=expected[offset]&15&~bits;expected[offset]=((expected[offset]&0xf0)|remaining)if remaining else 128
       else:
        shift=(unit-1-dx%unit)*(8//unit);bits=((1<<(8//unit))-1)<<shift
        expected[offset]=(expected[offset]&~bits)|(color<<shift)
    for offset in range(0,6144,256):remote.write(0xe00+offset,before[offset:offset+256])
    remote.write(0x2600,source)
    if mask:remote.write(0x2700,mask)
    destination=0xe00+y*32+x//unit
    packet=destination.to_bytes(2,'big')+b'\x26\0'+(b'\x27\0'if mask else b'\0\0')+bytes([stride,rows,repeat,align if kind==3 else align*(8//unit),kind|(128 if key=='opaque'else 0),0 if mask or key=='opaque'else key*(255 if kind==0 else 0x55)])
    remote.write(0x4c00,packet);remote.write(0x4300,b'\x4c\x80')
    for name,value in dict(x=0x4c00,y=0x1234,u=0x5678,s=0x4300,cc=original['cc']|0x50,pc=labels['coco_gfx_sprite']).items():remote.set_register(name,value)
    start=ticks(remote);remote.until(0x4c80);cycles=delta_cycles(start,ticks(remote));after=remote.registers()
    assert after['s']==0x4302 and after['y']==0x1234 and after['u']==0x5678 and after['dp']==original['dp'],'native ABI violation'
    actual=remote.read(0xe00,6144)
    assert actual==expected,(mode,key,align,repeat,[(i,a,b)for i,(a,b)in enumerate(zip(actual,expected))if a!=b][:8])
    reports.append(dict(key=key,alignment=align,row_repeat=repeat,cycles=cycles))
 for name in ['cc','a','b','dp','x','y','u','s','pc']:remote.set_register(name,original[name])
 return reports
