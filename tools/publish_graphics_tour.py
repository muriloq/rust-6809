#!/usr/bin/env python3
"""Publish a tested demo to every previously shared disk path, keeping backups."""
import argparse,hashlib,json,os,shutil,tempfile
from pathlib import Path
from ebdt_disk import read_files
ROOT=Path(__file__).resolve().parents[1]
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser(__doc__);p.add_argument('--build',type=Path,required=True);p.add_argument('--checks',type=Path,required=True);a=p.parse_args()
 source=a.build.resolve();checks=a.checks.resolve();manifest=json.loads((source/'manifest.json').read_text());report=json.loads((checks/'summary.json').read_text())
 digest=sha(source/'demo.dsk')
 if report.get('status')!='PASS' or digest!=report.get('disk_sha256') or digest!=manifest['disk_sha256']:raise SystemExit('Refusing to publish an unverified or mismatched disk')
 if sha(source/'demo-hdbdos.img')!=manifest['ide_sha256']:raise SystemExit('IDE image hash mismatch')
 files=read_files((source/'demo.dsk').read_bytes())
 for row in manifest['modes']:
  if hashlib.sha256(files[row['file']]['data']).hexdigest()!=row['sha256']:raise SystemExit('Embedded module hash mismatch: '+row['file'])
 manifest['status']='VERIFIED';manifest['verification']={'native_demo':str(checks/'summary.json')}
 (source/'manifest.json').write_text(json.dumps(manifest,indent=2,ensure_ascii=False)+'\n')
 backup=Path(tempfile.mkdtemp(prefix='graphics-published-backup-',dir=ROOT/'build'))
 def publish(src,target):
  if target.exists():
   old=backup/target.relative_to(ROOT/'build');old.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(target,old)
  target.parent.mkdir(parents=True,exist_ok=True);stage=target.with_name(target.name+'.updating')
  shutil.copyfile(src,stage);os.replace(stage,target)
  if sha(src)!=sha(target):raise SystemExit('Copy hash mismatch: '+str(target))
 for folder in ['graphics-tour-final','graphics-square-final','graphics-tour-demo','graphics-square-demo']:
  for name in ['demo.dsk','demo-hdbdos.img','README.md','manifest.json','preview.png']:
   if (source/name).exists():publish(source/name,ROOT/'build'/folder/name)
 for base in ['rust-coco-demo-selected-fonts','rust-coco-demo-mono5','rust-coco-demo-proportional5','rust-coco-demo-tiny-fonts']:
  for src,extension in [('demo.dsk','.dsk'),('demo-hdbdos.img','.img')]:publish(source/src,ROOT/'build'/(base+extension))
 print('Published all four shared demo folders, mono5 images and previous disk aliases.')
 print('DSK SHA256:',digest);print('Backups:',backup)
if __name__=='__main__':main()
