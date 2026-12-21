#!/usr/bin/env python3
"""Build an isolated XRoar with deterministic input and drive 0 media changes.
No guest instructions, RAM, result blocks or event timing are changed.
"""
import argparse,difflib,hashlib,json,shutil,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]


def patch(source):
 result={}
 p='src/joystick.c';old=(source/p).read_text();text=old
 anchor='int joystick_read_axis(int port, int axis_index) {'
 text=text.replace(anchor,'static int coco_test_axes[2][2]={{-1,-1},{-1,-1}};\nstatic int coco_test_buttons=-1;\nvoid coco_input_axis(unsigned port,unsigned axis,unsigned value){coco_test_axes[port][axis]=value;}\nvoid coco_input_buttons(unsigned value){coco_test_buttons=value;}\n'+anchor+'\n\tif(coco_test_axes[port][axis_index]>=0)return coco_test_axes[port][axis_index];')
 text=text.replace('int joystick_read_buttons(void) {','int joystick_read_buttons(void) {\n\tif(coco_test_buttons>=0)return coco_test_buttons;')
 result[p]=(old,text)
 p='src/gdb.c';old=(source/p).read_text();text=old
 text=text.replace('#include "machine.h"','#include "machine.h"\n#include "keyboard.h"\n#include "vdrive.h"\nextern void coco_input_axis(unsigned,unsigned,unsigned);\nextern void coco_input_buttons(unsigned);')
 anchor='\t} else if (0 == strcmp(cmd, "trace")) {'
 command=' } else if (0 == strcmp(cmd,"input")) {\n  unsigned port,axis,value,key,down;\n  if(!strcmp(args,"version"))sprintf(reply,"coco-input-v1\\n");\n  else if(!strcmp(args,"reset")){\n   struct keyboard_interface *ki=gip->machine->get_interface(gip->machine,"keyboard");\n   if(!ki)sprintf(reply,"error: no keyboard\\n");\n   else {for(unsigned i=0;i<8;i++){ki->keyboard_column[i]=~0u;ki->keyboard_row[i]=~0u;}DELEGATE_SAFE_CALL(ki->update);}\n  }\n  else if(!strcmp(args,"matrix")){\n   struct keyboard_interface *ki=gip->machine->get_interface(gip->machine,"keyboard");\n   if(!ki)sprintf(reply,"error: no keyboard\\n");\n   else sprintf(reply,"%02x %02x %02x %02x %02x %02x %02x %02x\\n",ki->keyboard_column[0]&255,ki->keyboard_column[1]&255,ki->keyboard_column[2]&255,ki->keyboard_column[3]&255,ki->keyboard_column[4]&255,ki->keyboard_column[5]&255,ki->keyboard_column[6]&255,ki->keyboard_column[7]&255);\n  }\n  else if(sscanf(args,"axis %u %u %u",&port,&axis,&value)==3&&port<2&&axis<2&&value<65536)coco_input_axis(port,axis,value);\n  else if(sscanf(args,"buttons %u",&value)==1&&value<16)coco_input_buttons(value);\n  else if(sscanf(args,"key %u %u",&key,&down)==2&&key<128&&down<2){\n   struct keyboard_interface *ki=gip->machine->get_interface(gip->machine,"keyboard");\n   if(!ki)sprintf(reply,"error: no keyboard\\n");\n   else if(down)keyboard_unicode_press(ki,key);else keyboard_unicode_release(ki,key);\n  }else sprintf(reply,"error: input command\\n");\n'
 disk_command = """	} else if (0 == strcmp(cmd, "disk0")) {
		if (*args) {
			xroar_insert_disk_file(0, args);
			if (!vdrive_disk_in_drive(xroar.vdrive_interface, 0))
				sprintf(reply, "error: disk could not be mounted\\n");
		} else {
			sprintf(reply, "error: disk image path required\\n");
		}
"""
 assert text.count(anchor)==1;text=text.replace(anchor,command+disk_command+anchor)
 result[p]=(old,text)
 return result

def main():
 p=argparse.ArgumentParser(__doc__);p.add_argument('--source',type=Path,default=ROOT/'.sources/xroar');p.add_argument('--jobs',type=int,default=4);args=p.parse_args()
 changes=patch(args.source)
 out=ROOT/'build/xroar-input';src=out/'source';build=out/'build';prefix=ROOT/'.tools/xroar-input'
 digest=hashlib.sha256(''.join(after for _,after in changes.values()).encode()).hexdigest()
 binary=prefix/'bin/xroar';stamp=out/'fingerprint'
 if binary.exists() and stamp.exists() and stamp.read_text()==digest:print(binary);return
 out.mkdir(parents=True,exist_ok=True);shutil.copytree(args.source,src,dirs_exist_ok=True,ignore=shutil.ignore_patterns('.git','*.o','.deps','autom4te.cache'))
 diff=[]
 for name,(before,after) in changes.items():
  (src/name).write_text(after)
  diff.extend(difflib.unified_diff(before.splitlines(True),after.splitlines(True),fromfile='a/'+name,tofile='b/'+name))
 (ROOT/'patches/xroar-input-devices.patch').write_text(''.join(diff))
 build.mkdir(exist_ok=True)
 with (out/'build.log').open('w') as log:
  for cmd in [[str(src/'configure'),'--prefix='+str(prefix),'--enable-gdb-target','--without-gtk2','--without-gtk3','--without-alsa','--without-pulse'],['make','-j'+str(args.jobs)],['make','install']]:subprocess.run(cmd,cwd=build,stdout=log,stderr=log,check=True)
 stamp.write_text(digest)
 (out/'manifest.json').write_text(json.dumps(dict(source=str(args.source),source_changes_sha256=digest,patch_sha256=hashlib.sha256((ROOT/'patches/xroar-input-devices.patch').read_bytes()).hexdigest(),binary=str(binary),binary_sha256=hashlib.sha256(binary.read_bytes()).hexdigest()),indent=2)+'\n')
 print(binary)


if __name__=='__main__':main()
