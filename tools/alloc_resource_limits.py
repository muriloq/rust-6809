#!/usr/bin/env python3
"""Establish an initial reviewed resource baseline; never overwrite existing limits."""
import argparse,json
from pathlib import Path

def proposed(rows):
 def ceil16(n):return ((n+15)//16)*16
 limits={}
 for row in rows:
  if row['peak_stack_bytes']>1984:raise ValueError('observed stack exceeds 2 KiB budget minus 64-byte caller reserve')
  if row['peak_heap_bytes']>512:raise ValueError('observed global heap exceeds physical test arena')
  key=row['profile']+'/'+row['id']+'/O'+row['opt']
  if key in limits:raise ValueError('duplicate resource record')
  limits[key]=dict(code_bytes=ceil16((row['code_bytes']*105+99)//100+64),
   static_ram_bytes=ceil16(row['static_ram_bytes']+32),
   peak_stack_bytes=min(1984,ceil16((row['peak_stack_bytes']*110+99)//100+32)),
   peak_heap_bytes=min(512,ceil16(row['peak_heap_bytes']+16))if row['peak_heap_bytes']else 0)
 return limits

def main():
 p=argparse.ArgumentParser(__doc__);p.add_argument('--resources',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
 if a.output.exists():p.error('refusing to replace existing resource limits; investigate the regression first')
 report=json.loads(a.resources.read_text())
 if report['status']!='PASS'or not report['results']:raise ValueError('complete measured resources required')
 a.output.write_text(json.dumps(proposed(report['results']),indent=2)+'\n')
 print('Initial ceilings written; review before qualifying:',a.output)
if __name__=='__main__':main()
