"""Independent document reflow, geometry and pixel oracle for the console demo."""
import textwrap,unicodedata
from functools import lru_cache
GEOMETRY={'pmode4':(256,192,0,6,0xf0),'pmode2':(128,192,0,5,0xd0),'pmode3':(128,192,1,6,0xe0),'sg8':(64,64,3,2,0),'sg12':(64,96,3,4,0),'sg24':(64,192,3,6,0)}
LINES=[
 ('Olá, Crustáceos!',0),('Minúsculas: ação, café, português.',0),('Negrito: ÁÉÍÓÚ ãõç',1),
 ('Sublinhado: àâêô ü',2),('Tracejado: Olá, Crustáceos!',8),
 ('Inverso: À noite, ação, café.',4),('Inverso e tracejado: ABC abc Çç',12),
 ('Esta é uma linha longa, preservada inteira: use as setas para percorrer o texto e W para reorganizar as palavras. Nenhuma parte escondida é descartada quando mudamos a janela.',0),
 ('À noite, vovô Kowalsky vê o ímã cair perto dos botões do pinguim queixoso, põe açúcar, água e chá de tâmaras, e dá um pé de alface ao jabuti feliz.',0),
 ('',0),('Setas: navegação horizontal e vertical.',0),('Home/End: início e fim da frase.',0),
 ('Shift + seta: rolagem por página.',0),('W: quebra de palavras. C: cores.',0),
 ('S: próxima fonte. Q: menu.',0),('+-+',0),('| |',0),('+-+',0)]
PAN_LINES={7,8}

def geometry(mode,pitch,nominal):
 if mode=='native':return dict(columns=30,rows=10,x=1,y=4,cw=8,ch=12,sx=1,sy=1)
 w,h,_,_,_=GEOMETRY[mode];sx,sy=(3,4)if mode=='sg8'else(1,2)if mode=='sg12'else(1,256//w);fw=3 if pitch==4 else 5;fh=8 if pitch==4 else 7
 cw=pitch if sx==1 else fw*sx+1;ch=fh*sy+3;columns=min(nominal,(w-4)//cw);available=h-9-5*sy;rows=available//ch
 return dict(columns=columns,rows=rows,x=(w-columns*cw-4)//2+2,y=6+5*sy+(available-rows*ch)//2,cw=cw,ch=ch,sx=sx,sy=sy,fw=fw,fh=fh,frame_x=0,frame_y=1,frame_w=w,frame_h=h-2)
def word_lines(text,width):
 if not text:return ['']
 result=[];line=''
 for word in text.split(' '):
  if line and len(line)+1+len(word)<=width:line+=' '+word;continue
  if line:result.append(line);line=''
  while len(word)>width:result.append(word[:width]);word=word[width:]
  line=word
 if line:result.append(line)
 return result
class View:
 def __init__(self,g,wrap=False):self.g=g;self.x=0;self.y=0;self.old_x=0;self.wrap=wrap
 def spans(self):
  out=[]
  for line,(text,flags)in enumerate(LINES):
   parts=word_lines(text,self.g['columns'])if self.wrap and line < 15 else[text]
   at=0
   for part in parts or['']:
    start=text.find(part,at);out.append((part,flags,line,start));at=start+len(part)
  return out
 def pan(self,dx,dy):
  self.x=0 if self.wrap else max(0,min(max(len(LINES[i][0])for i in PAN_LINES)-self.g['columns'],self.x+dx));self.y=max(0,min(len(self.spans())-self.g['rows'],self.y+dy))
 def toggle(self):
  spans=self.spans();_,_,line,column=spans[self.y];column=column if self.wrap else self.x if line in PAN_LINES else 0
  if not self.wrap:self.old_x=self.x;self.x=0
  else:self.x=self.old_x
  self.wrap=not self.wrap;spans=self.spans();self.y=max(i for i,s in enumerate(spans)if s[2]==line and s[3]<=column);self.y=min(self.y,max(0,len(spans)-self.g['rows']))
 def grid(self):
  spans=self.spans();g=self.g;top=max(0,(g['rows']-len(spans))//2);grid=[]
  for y in range(g['rows']):
   i=y-top+self.y;text,flags,line,_=spans[i]if 0<=i<len(spans)else('',0,-1,0);row=[(32,0)]*g['columns']
   left=max(0,(g['columns']-len(text))//2);shown=text[min(self.x,max(0,len(text)-g["columns"])):] if line in PAN_LINES else text
   for x,ch in enumerate(shown[:g['columns']]):row[left+x]=(ord(ch),flags)
   grid.append(row)
  return grid
 def key(self,key):
  if key in (8,72):self.pan(-4,0)
  elif key in (9,76):self.pan(4,0)
  elif key in (94,75):self.pan(0,-1)
  elif key in (10,74):self.pan(0,1)
  elif key in (95,91):self.pan(0,(-1 if key==95 else 1)*self.g["rows"])
  elif key in (12,66,69):
   span_rows=[i for i,span in enumerate(self.spans()) if span[2]==7]
   self.y=min(span_rows[-1 if key==69 else 0],max(0,len(self.spans())-self.g["rows"]))
   self.x=max(0,len(LINES[7][0])-self.g["columns"]) if key==69 and not self.wrap else 0
  elif key==87:self.toggle()
def palette(mode,phase):
 if mode=='pmode3':f=(3+(phase>>1))&3;b=(f+1)&3
 elif mode in ('sg8','sg12','sg24'):f,b=8|((phase>>1)&7),0
 else:f,b=1,0
 return (b,f)if phase&1 else(f,b)
def fold(code):return code-32 if 97<=code<=122 or 224<=code<=246 or 248<=code<=254 else code
@lru_cache(maxsize=128)
def ink_plane(mode,pitch,nominal,x,y,wrap,font):
 g=geometry(mode,pitch,nominal);view=View(g,wrap);view.x=x;view.y=y;w,h,kind,_,_=GEOMETRY[mode];stride=w//(8 if kind==0 else 4 if kind==1 else 2);ink=bytearray(stride*h)
 def dot(px,py,toggle=False):
  group=(8 if kind==0 else 4 if kind==1 else 2)
  at=py*stride+px//group
  mask=(128>>(px%8)) if kind==0 else (3<<((3-px%4)*2)) if kind==1 else (10 if px%2==0 else 5)
  ink[at]=ink[at]^mask if toggle else ink[at]|mask
 def rect(x,y,w,h):
  for py in range(y,y+h):
   for px in range(x,x+w):dot(px,py)
 fx=g['frame_x'];fy=1;fw=g['frame_w'];fh=h-2;rect(fx,fy,fw,1);rect(fx,fy+fh-1,fw,1);rect(fx,fy,1,fh);rect(fx+fw-1,fy,1,fh);rect(fx,4+5*g['sy'],fw,1)
 left=g['x']-1;right=g['x']+g['columns']*g['cw'];top=g['y']-1;bottom=g['y']+g['rows']*g['ch']
 rect(left,top,right-left+1,1);rect(left,bottom,right-left+1,1)
 rect(left,top+1,1,bottom-top-1);rect(right,top+1,1,bottom-top-1)
 header={'W':[160,160,224,224,160],'O':[64,160,160,160,64],'N':[160,224,224,224,160],'F':[224,128,192,128,128],':':[0,64,0,64,0],' ':[0]*5};label='W:ON 'if wrap else'W:OFF';hp=3*g['sx']+1;hx=(w-hp*5)//2
 for c,ch in enumerate(label):
  for gy,bits in enumerate(header[ch]):
   for gx in range(3):
    if bits&(128>>gx):rect(hx+c*hp+gx*g['sx'],3+gy*g['sy'],g['sx'],g['sy'])
 for row,cells in enumerate(view.grid()):
  for col,(code,flags)in enumerate(cells):
   if g['fw']==3:code=fold(code)
   i=code-32 if 32<=code<128 else code-96 if code>=192 else 0 if code==160 else 31
   bitmap=font[i*g['fh']:(i+1)*g['fh']];px=g['x']+col*g['cw'];py=g['y']+row*g['ch'];left=(g['cw']-g['fw']-1)//2 if g['cw']>=8 and g['sx']==1 else 0
   for gy,bits in enumerate(bitmap):
    if flags&1 and g['fw']==5:bits|=bits>>1
    for gx in range(g['fw']):
     if bits&(128>>gx):rect(px+left+gx*g['sx'],py+gy*g['sy'],g['sx'],g['sy'])
   uy=py+g['fh']*g['sy']+1
   for gx in range(g['cw']):
    if flags&2 or flags&8 and (px+gx)%4!=3:dot(px+gx,uy)
   if flags&4:
    for gy in range(g['ch']):
     for gx in range(g['cw']):dot(px+gx,py+gy,True)
 return bytes(ink)
def expected(mode,pitch,nominal,view,phase,font):
 if mode=='native':
  out=bytearray([32|(0 if phase&1 else 64)])*512
  for y in range(1,15):
   for x in range(32):
    mask=(12 if y==1 else 0)|(3 if y in (3,14)else 0)|(10 if x==0 else 0)|(5 if x==31 else 0)
    if mask:out[y*32+x]=128|(mask^15 if phase&1==0 else mask)
  for x,ch in enumerate('W:ON 'if view.wrap else'W:OFF'):out[2*32+13+x]=(ord(ch)&63)|(0 if phase&1 else 64)
  for y,row in enumerate(view.grid()):
   for x,(code,flags)in enumerate(row):
    ch=''.join(c for c in unicodedata.normalize('NFD',chr(code))if not unicodedata.combining(c)).upper();out[(y+4)*32+x+1]=(ord(ch[0])&63)|(0 if bool(phase&1)^bool(flags&4) else 64)
  return bytes(out)
 ink=ink_plane(mode,pitch,nominal,view.x,view.y,view.wrap,font);fg,bg=palette(mode,phase);kind=GEOMETRY[mode][2]
 if kind<2:
  f=fg*(255 if kind==0 else 85);b=bg*(255 if kind==0 else 85);return bytes((f&i)|(b&(255^i))for i in ink)
 attr=128|(((fg|bg)&7)<<4)
 return bytes(attr|bits if(bits:=((i if fg else 0)|((15^i)if bg else 0)))else 128 for i in ink)
