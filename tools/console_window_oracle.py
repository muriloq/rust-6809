"""Independent document reflow, geometry and pixel oracle for the console demo."""
import unicodedata
from functools import lru_cache
GEOMETRY={'pmode4':(256,192,0,6,0xf0),'pmode2':(128,192,0,5,0xd0),'pmode3':(128,192,1,6,0xe0),'sg8':(64,64,3,2,0),'sg12':(64,96,3,4,0),'sg24':(64,192,3,6,0)}
SAMPLES=[
 ('Olá, Crustáceos!',0),('Negrito: ÁÉÍÓÚ ãõç',1),('Minúsculas: ação, café, português.',0),
 ('Sublinhado: àâêô ü',2),('Tracejado: Olá, Crustáceos!',8),
 ('Inverso: À noite, ação, café.',4),('Inverso e tracejado: ABC abc Çç',12)]
LINES=[
 ('Esta é uma linha longa, preservada inteira: use as setas para percorrer o texto e W para reorganizar as palavras. Nenhuma parte escondida é descartada quando mudamos a janela.',0),
 ('À noite, vovô Kowalsky vê o ímã cair perto dos botões do pinguim queixoso, põe açúcar, água e chá de tâmaras, e dá um pé de alface ao jabuti feliz.',0)]

def geometry(mode,pitch,nominal):
 if mode=='native':
  return dict(columns=20,rows=6,x=6,y=5,cw=8,ch=12,grid_columns=32,grid_rows=16,ox=6,oy=5,stride=32,body_rows=15,scroll_line=1)
 w,h,_,_,_=GEOMETRY[mode];sx,sy=(3,4)if mode=='sg8'else(1,2)if mode=='sg12'else(1,256//w)
 fw,fh=(3,8)if pitch==4 else(5,7)
 cw=pitch if sx==1 else fw*sx+1;ch=fh*sy+3
 grid_columns=min(nominal,(w-4)//cw)
 if (w-grid_columns*cw)//2%2:grid_columns-=1
 grid_rows=(h-9-5*sy)//ch
 gx,gy=(w-grid_columns*cw)//2,(h-grid_rows*ch)//2
 header_height=5*(2 if mode=='sg8' else sy)
 header_y=min(3,gy-header_height) if gy>=header_height else 3
 columns=min(grid_columns,max(1,(w*2//3-2)//cw))
 rows=min(grid_rows,max(1,(h//2-2)//ch))
 ox,oy=(grid_columns-columns)//2,(grid_rows-rows)//2
 return dict(columns=columns,rows=rows,x=gx+ox*cw,y=gy+oy*ch,cw=cw,ch=ch,sx=sx,sy=sy,fw=fw,fh=fh,
             gx=gx,gy=gy,grid_columns=grid_columns,grid_rows=grid_rows,ox=ox,oy=oy,
             stride=w//(8 if GEOMETRY[mode][2]==0 else 4 if GEOMETRY[mode][2]==1 else 2),
             body_rows=h-header_y-header_height,header_y=header_y,header_height=header_height,scroll_line=ch)

def sample_rows(g,native,wrap):
 top,bottom=g['oy'],g['oy']+g['rows']
 if native:rows=[*range(1,top-1),*range(bottom+1,g['grid_rows'])]
 else:
  first=int(g['gy']<g['header_y']+g['header_height'])
  rows=[*range(first,top),*range(bottom+1,g['grid_rows'])]
 out=[]
 spans=((part,flags) for text,flags in SAMPLES
        for part in (word_lines(text,g['grid_columns']) if wrap else [text]))
 for y,(text,flags) in zip(rows,spans):
  text=text[:g['grid_columns']]
  left=(g['grid_columns']-len(text))//2
  out.extend((left+x,y,ord(ch),flags)for x,ch in enumerate(text))
 return out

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
 def __init__(self,g,wrap=False):self.g=g;self.x=0;self.y=0;self.old_x=0;self.wrap=wrap;self.focused=True;self.outer_x=0;self.outer_y=0;self.outer_wrap=False
 def spans(self):
  out=[]
  for line,(text,flags)in enumerate(LINES):
   parts=word_lines(text,self.g['columns'])if self.wrap else[text]
   at=0
   for part in parts or['']:
    start=text.find(part,at);out.append((part,flags,line,start));at=start+len(part)
  return out
 def pan(self,dx,dy):
  self.x=0 if self.wrap else max(0,min(max(len(text)for text,_ in LINES)-self.g['columns'],self.x+dx));self.y=max(0,min(len(self.spans())-self.g['rows'],self.y+dy))
 def toggle(self):
  spans=self.spans();_,_,line,column=spans[self.y];column=column if self.wrap else self.x
  if not self.wrap:self.old_x=self.x;self.x=0
  else:self.x=self.old_x
  self.wrap=not self.wrap;spans=self.spans();self.y=max(i for i,s in enumerate(spans)if s[2]==line and s[3]<=column);self.y=min(self.y,max(0,len(spans)-self.g['rows']))
 def grid(self):
  spans=self.spans();g=self.g;top=max(0,(g['rows']-len(spans))//2);grid=[]
  for y in range(g['rows']):
   i=y-top+self.y;text,flags,line,_=spans[i]if 0<=i<len(spans)else('',0,-1,0);row=[(32,0)]*g['columns']
   left=max(0,(g['columns']-len(text))//2);shown=text[min(self.x,max(0,len(text)-g["columns"])):]
   for x,ch in enumerate(shown[:g['columns']]):row[left+x]=(ord(ch),flags)
   grid.append(row)
  return grid
 def state(self):
  return self.x,self.y,self.focused,self.outer_x,self.outer_y,self.outer_wrap
 def key(self,key):
  if key==12:self.focused=not self.focused;return
  if key==87:
   if self.focused:self.toggle()
   else:self.outer_wrap=not self.outer_wrap
   return
  width=self.g['columns'] if self.focused else self.g['stride']//2
  height=self.g['rows'] if self.focused else self.g['body_rows']//2
  horizontal=4 if self.focused else 1
  vertical=1 if self.focused else self.g['scroll_line']
  dx,dy={
   8:(-horizontal,0),72:(-horizontal,0),9:(horizontal,0),76:(horizontal,0),
   94:(0,-vertical),75:(0,-vertical),10:(0,vertical),74:(0,vertical),
   95:(0,-height),91:(0,height),21:(-width,0),93:(width,0),
  }.get(key,(0,0))
  if self.focused:self.pan(dx,dy)
  else:
   self.outer_x=max(0,min(width,self.outer_x+dx));self.outer_y=max(0,min(height,self.outer_y+dy))
def moved_body(frame,g,blank,view):
 if view.focused:return bytes(frame)
 stride=g['stride']
 header=len(frame)-g['body_rows']*stride
 x,y=view.outer_x,view.outer_y
 lines=[frame[:header]]
 for row in range(y,g['body_rows']):
  at=header+row*stride
  lines.append(frame[at+x:at+stride]+bytes([blank])*x)
 lines.append(bytes([blank])*(y*stride))
 return b''.join(lines)
def palette(mode,phase):
 if mode=='pmode3':f=(3+(phase>>1))&3;b=(f+1)&3
 elif mode in ('sg8','sg12','sg24'):f,b=8|((phase>>1)&7),0
 else:f,b=1,0
 return (b,f)if phase&1 else(f,b)
def fold(code):return code-32 if 97<=code<=122 or 224<=code<=246 or 248<=code<=254 else code
@lru_cache(maxsize=128)
def ink_plane(mode,pitch,nominal,x,y,wrap,font,focused,outer_wrap):
 g=geometry(mode,pitch,nominal);view=View(g,wrap);view.x=x;view.y=y;w,h,kind,_,_=GEOMETRY[mode];stride=w//(8 if kind==0 else 4 if kind==1 else 2);ink=bytearray(stride*h)
 def dot(px,py,toggle=False):
  group=(8 if kind==0 else 4 if kind==1 else 2)
  at=py*stride+px//group
  mask=(128>>(px%8)) if kind==0 else (3<<((3-px%4)*2)) if kind==1 else (10 if px%2==0 else 5)
  ink[at]=ink[at]^mask if toggle else ink[at]|mask
 def rect(x,y,w,h):
  for py in range(y,y+h):
   for px in range(x,x+w):dot(px,py)
 left=g['x']-1;right=g['x']+g['columns']*g['cw'];top=g['y']-1;bottom=g['y']+g['rows']*g['ch']
 for x in range(left,right+1):
  if focused or (x-left)&4==0:dot(x,top);dot(x,bottom)
 for y in range(top+1,bottom):
  if focused or (y-top)&4==0:dot(left,y);dot(right,y)
 header={'W':[160,160,224,224,160],'O':[64,160,160,160,64],'N':[160,224,224,224,160],'F':[224,128,192,128,128],':':[0,64,0,64,0],' ':[0]*5};label='W:ON 'if (wrap if focused else outer_wrap)else'W:OFF';hp=3*g['sx']+1;hx=(w-hp*5)//2;hy=2 if mode=='sg8' else g['sy']
 for c,ch in enumerate(label):
  for gy,bits in enumerate(header[ch]):
   for gx in range(3):
    if bits&(128>>gx):rect(hx+c*hp+gx*g['sx'],g['header_y']+gy*hy,g['sx'],hy)
 cells=sample_rows(g,False,outer_wrap)
 cells.extend((x+g['ox'],y+g['oy'],code,flags)for y,row in enumerate(view.grid())for x,(code,flags)in enumerate(row))
 for col,row,code,flags in cells:
  if g['fw']==3:code=fold(code)
  i=code-32 if 32<=code<128 else code-96 if code>=192 else 0 if code==160 else 31
  bitmap=font[i*g['fh']:(i+1)*g['fh']];px=g['gx']+col*g['cw'];py=g['gy']+row*g['ch'];left=(g['cw']-g['fw']-1)//2 if g['cw']>=8 and g['sx']==1 else 0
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
  g=view.g
  left,top=g['x']-1,g['y']-1;right=left+g['columns']+1;bottom=top+g['rows']+1
  for y in range(top,bottom+1):
   for x in range(left,right+1):
    edge=x in (left,right)
    if y in (top,bottom):char='+' if edge else '-' if view.focused or (x-left)%2==0 else ' '
    else:char=('!' if view.focused or (y-top)%2==0 else ' ') if edge else ''
    if char:out[y*32+x]=(ord(char)&63)|(0 if phase&1 else 64)
  for x,ch in enumerate('W:ON 'if (view.wrap if view.focused else view.outer_wrap)else'W:OFF'):out[13+x]=(ord(ch)&63)|(0 if phase&1 else 64)
  cells=sample_rows(g,True,view.outer_wrap)
  cells.extend((x+g['x'],y+g['y'],code,flags)for y,row in enumerate(view.grid())for x,(code,flags)in enumerate(row))
  for x,y,code,flags in cells:
   ch=''.join(c for c in unicodedata.normalize('NFD',chr(code))if not unicodedata.combining(c)).upper();out[y*32+x]=(ord(ch[0])&63)|(0 if bool(phase&1)^bool(flags&4) else 64)
  return moved_body(bytes(out),g,0x20 if phase&1 else 0x60,view)
 ink=ink_plane(mode,pitch,nominal,view.x,view.y,view.wrap,font,view.focused,view.outer_wrap);fg,bg=palette(mode,phase);kind=GEOMETRY[mode][2]
 if kind<2:
  f=fg*(255 if kind==0 else 85);b=bg*(255 if kind==0 else 85)
  return moved_body(bytes((f&i)|(b&(255^i))for i in ink),view.g,b,view)
 attr=128|(((fg|bg)&7)<<4)
 return moved_body(bytes(attr|bits if(bits:=((i if fg else 0)|((15^i)if bg else 0)))else 128 for i in ink),
                   view.g,attr|15 if bg else 128,view)
