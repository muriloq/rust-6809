"""Generate mode-specific opaque row-copy kernels; data remains borrowed, not compiled into code."""
from pathlib import Path

def generate(mode,output,sizes=(16,32),*,row_repeat=None,bitmap_background=0):
 unit,repeat={'pmode3':(4,2),'pmode4':(8,1),'sg24':(2,4)}[mode]
 if row_repeat is not None:repeat=row_repeat
 widths=sorted({size//unit+extra for size in sizes for extra in (0,1)})
 text=['/* Generated opaque sprite kernels. X=packet(dst,src,rows,width,repeat). S stays valid for IRQ. */']
 for width in widths:
  for stack in [False,True]:
   name=f'sprite_{"stack"if stack else"words"}_{width}'
   text += [f'.section .text.{name},"ax",@progbits',f'.globl {name}',name+':',' pshs y,u',' ldy ,x',' ldu 2,x',' ldb 4,x',' pshs b',f'.L{name}_row:']
   if not stack:
    for offset in range(0,width-1,2):
     text+=[' ldd ,u++']+[f' std {offset+r*32},y'for r in range(repeat)]
    if width%2:text+=[' lda ,u+']+[f' sta {width-1+r*32},y'for r in range(repeat)]
   else:
    text+=[' pshs x,y,u',' tfr u,x',f' leau {width},y']
    left=width
    while left:
     size=min(6,left)
     if size in (3,5):size=1
     offset=left-size
     if size==6:text+=[' pshs x']
     text += [f' lda {offset},x']if size==1 else[f' ldd {offset},x']
     if size>=4:text += [f' ldy {offset+(4 if size==6 else 2)},x']
     if size==6:text += [f' ldx {offset+2},x']
     regs={1:'a',2:'d',4:'d,y',6:'d,x,y'}[size]
     for r in range(repeat):
      if r:text += [f' leau {32+size},u']
      text += [' pshu '+regs]
     if repeat>1:text += [f' leau {-32*(repeat-1)},u']
     if size==6:text+=[' puls x']
     left-=size
    text+=[' puls x,y,u',f' leau {width},u',f' leay {repeat*32},y']
   if not stack:text += [f' leay {repeat*32},y']
   text+=[' dec ,s',f' lbne .L{name}_row',' leas 1,s',' puls y,u,pc']
 text += r"""
.section .text.sprite_copy_generic,"ax",@progbits
.globl sprite_copy_generic
sprite_copy_generic:
 pshs y,u
 ldy ,x
 ldu 2,x
 ldb 4,x
 pshs b
.Lgeneric_row:
 ldb 5,x
 pshs b
.Lgeneric_byte:
 lda ,u+
 pshs y
 ldb 6,x
.Lgeneric_repeat:
 sta ,y
 leay 32,y
 decb
 bne .Lgeneric_repeat
 puls y
 leay 1,y
 dec ,s
 bne .Lgeneric_byte
 leas 1,s
 clra
 ldb 6,x
 aslb
 aslb
 aslb
 aslb
 aslb
 subb 5,x
 sbca #0
 leay d,y
 dec ,s
 bne .Lgeneric_row
 leas 1,s
 puls y,u,pc
.section .text.sprite_clear_rect,"ax",@progbits
.globl sprite_clear_rect
sprite_clear_rect:
 pshs y
 ldy ,x
 ldb 3,x
 beq .Lclear_done
 pshs b
.Lclear_row:
 ldb 2,x
 beq .Lclear_next
 lda 4,x
.Lclear_byte:
 sta ,y+
 decb
 bne .Lclear_byte
.Lclear_next:
 ldb #32
 subb 2,x
 leay b,y
 dec ,s
 bne .Lclear_row
 leas 1,s
.Lclear_done:
 puls y,pc
""".splitlines()
 text += r"""
.section .text.sprite_clear_rect_stack,"ax",@progbits
.globl sprite_clear_rect_stack
sprite_clear_rect_stack:
 pshs y,u
 ldy ,x
 ldb 3,x
 beq .Lcs_done
 pshs b
 ldb 2,x
 pshs b
 clra
.Lcs_divide:
 cmpb #6
 blo .Lcs_divided
 subb #6
 inca
 bra .Lcs_divide
.Lcs_divided:
 pshs d
 lda 4,x
 tfr a,b
 pshs d
 /* Locals: fill(2), six-byte blocks, tail, width, height. S is IRQ-safe. */
.Lcs_row:
 pshs x,y
 clra
 ldb 8,s
 leau d,y
 ldb 6,s
 pshs b
 ldd 5,s
 tfr d,x
 tfr d,y
 tst ,s
 beq .Lcs_tail
.Lcs_six:
 pshu d,x,y
 dec ,s
 bne .Lcs_six
.Lcs_tail:
 ldb 8,s
 beq .Lcs_next
.Lcs_one:
 sta ,-u
 decb
 bne .Lcs_one
.Lcs_next:
 leas 1,s
 puls x,y
 leay 32,y
 dec 5,s
 bne .Lcs_row
 leas 6,s
.Lcs_done:
 puls y,u,pc
""".splitlines()
 for phase in range(unit):
  name=f'sprite_cache_{phase}'
  text += [f'.section .text.{name},"ax",@progbits',f'.globl {name}',name+':',' pshs y,u',' leas -5,s',' ldy ,x',' ldu 2,x',' ldb 5,x',' stb ,s',f'.L{name}_row:',' ldb 4,x',' stb 1,s',' lda #128'if mode=='sg24'else' clra',' sta 2,s',f'.L{name}_byte:',' lda ,u+']
  if phase==0:text+=[' sta ,y+']
  elif mode!='sg24':
   shift=phase*(8//unit)
   xor_background = [f' eora #{bitmap_background}'] if bitmap_background else []
   text+=xor_background+[' sta 3,s']+[' lsra']*shift+[' ora 2,s']+xor_background+[' sta ,y+',' lda 3,s']+[' lsla']*(8-shift)+[' sta 2,s']
  else:
   text += [' sta 3,s',' anda #10',f' beq .L{name}_leftonly',' lda 2,s',' anda #10',' sta 4,s',' lda 3,s',' anda #0xf0',' ora #5',' ora 4,s',f' bra .L{name}_out',f'.L{name}_leftonly:',' lda 2,s',f'.L{name}_out:',' sta ,y+',' lda 3,s',' anda #5',f' beq .L{name}_black',' lda 3,s',' anda #0xf0',' ora #10',f' bra .L{name}_carry',f'.L{name}_black:',' lda #128',f'.L{name}_carry:',' sta 2,s']
  text+=[' dec 1,s',f' bne .L{name}_byte']
  if phase:
   text+=[' lda 2,s']
   if bitmap_background:text += [f' eora #{bitmap_background}']
   text+=[' sta ,y+']
  text+=[' dec ,s',f' bne .L{name}_row',' leas 5,s',' puls y,u,pc']
 Path(output).write_text('\n'.join(text)+'\n')
