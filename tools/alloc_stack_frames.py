"""Static MC6809 prologue reservations, distinct from observed call-chain peaks."""
import re

def reservations(assembly):
 result=[]
 for name in re.findall(r'^\s*\.type\s+([^,]+),@function',assembly,re.M):
  at=assembly.find('\n'+name+':')
  if at<0:continue
  lines=assembly[at+len(name)+2:].splitlines();prologue=[]
  for line in lines[:24]:
   if re.match(r'\.L',line)or re.search(r'\b(?:lbsr|jsr|rts|jmp|bra|lbra)\b',line):break
   prologue.append(line)
  text='\n'.join(prologue);found=re.search(r'\bleas\s+-(\d+),s\b',text)
  if found:
   category='allocator/runtime'if any(n in name for n in ['coco_runtime','api_verifier'])else'core/alloc'if any(n in name for n in ['_4core','_5alloc'])else'application'
   result.append(dict(symbol=name,category=category,fixed_reservation_bytes=int(found[1]),aligns_stack_16=bool(re.search(r'andb\s+#240',text))))
 return sorted(result,key=lambda r:(-r['fixed_reservation_bytes'],r['symbol']))
