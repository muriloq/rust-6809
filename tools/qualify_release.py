#!/usr/bin/env python3
"""Qualify one clean commit, package it, and test its SDK after extraction."""
import argparse,json,subprocess,sys,time
from pathlib import Path
from package_release import identity,sha
ROOT=Path(__file__).resolve().parents[1]
def main():
 p=argparse.ArgumentParser(__doc__);p.add_argument('--output',type=Path,required=True);p.add_argument('--jobs',type=int,default=4);p.add_argument('--resume',action='store_true');p.add_argument('--campaign',type=Path,help='reaudit an unchanged prior compiler/std campaign before fresh integration gates');a=p.parse_args()
 commit=identity();out=a.output.resolve()
 from campaign import Journal,inputs,archive
 journal=Journal(out,a.resume,commit=commit,version=(ROOT/'VERSION').read_text().strip())
 archive(out/'artifacts/release-ready.json')
 report=journal.report
 def stage(name,command):
  passed=journal.stage(name,command)
  if not passed:journal.finish()
  return passed
 if not stage('ci',[sys.executable,'tools/ci.py','full','--output',out/'ci','--jobs',a.jobs,*(['--campaign',a.campaign.resolve()]if a.campaign else[])]):return 1
 if identity()!=commit or inputs()!=journal.report['inputs']:raise RuntimeError('campaign inputs changed during qualification')
 report['compiler_sha256']=sha(ROOT/'build/rust/host/stage1/bin/rustc')
 (out/'ci-qualification.json').write_text(json.dumps(dict(status='PASS',commit=commit,compiler_sha256=report['compiler_sha256'],ci_report_sha256=sha(out/'ci/summary.json')),indent=2)+'\n')
 if not stage('package',[sys.executable,'tools/package_release.py','--output',out/'artifacts','--qualification',out/'ci-qualification.json']):return 1
 sdk=next((out/'artifacts').glob('*-linux-x86_64.tar.gz'))
 if not stage('installed-sdk',[sys.executable,'tools/test_sdk.py','--archive',sdk,'--output',out/'installed-sdk','--boot-disk',out/'ci/libraries/console/media/l2/boot.dsk','--runtime-archive',ROOT/'.tools/mc6809.tar.xz','--jobs',a.jobs]):return 1
 if identity()!=commit or inputs()!=journal.report['inputs']:raise RuntimeError('campaign inputs changed during SDK checks')
 report['status']='PASS';report['artifacts']=json.loads((out/'artifacts/manifest.json').read_text())
 (out/'summary.json').write_text(json.dumps(report,indent=2)+'\n')
 (out/'artifacts/release-ready.json').write_text(json.dumps(dict(status='PASS',commit=commit,version=report['version'],artifacts=report['artifacts']['artifacts'],qualification_sha256=sha(out/'summary.json')),indent=2)+'\n')
 print('PASS: release candidate '+report['version']+' at '+commit,flush=True);return 0
if __name__=='__main__':raise SystemExit(main())
