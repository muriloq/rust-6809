#!/usr/bin/env python3
"""Compile an application-owned 6x7 console glyph subset, without external font assets."""
import argparse,json
from pathlib import Path
from compile_fonts import generate

def main():
 p=argparse.ArgumentParser(__doc__);p.add_argument('--input',required=True,type=Path);p.add_argument('--output',required=True,type=Path);p.add_argument('--prefix',required=True);p.add_argument('--text',required=True);a=p.parse_args()
 source=json.loads(a.input.read_text());asm,rust,meta=generate(source,'pmode4',a.text,a.prefix,2,1,1);a.output.mkdir(parents=True,exist_ok=True)
 for name,data in [('font.S',asm),('font.rs',rust),('manifest.json',json.dumps(meta,indent=2)+'\n')]: (a.output/name).write_text(data)
if __name__=='__main__':main()
