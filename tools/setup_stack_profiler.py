#!/usr/bin/env python3
"""Build an isolated, read-only stack-observation XRoar variant.

The normal installed emulator is untouched. The patch observes S at instruction
boundaries (including reserved but unwritten frames), with an optional CoCo 3
MMU/process filter. It changes neither guest instructions nor emulated cycles.
"""
import argparse,difflib,hashlib,json,shutil,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

OBSERVER=r'''
/* Read-only profiler; guest state and event clock are never written. */
static struct machine *coco_profile_machine;
static int coco_profile_active, coco_profile_init = -1, coco_profile_page = -1;
static unsigned coco_profile_lo, coco_profile_hi, coco_profile_bank;
static unsigned coco_profile_min, coco_profile_max, coco_profile_bad;
static unsigned long long coco_profile_observations;
static unsigned coco_code_lo, coco_code_hi;
static int coco_code_active, coco_ram_active;
static unsigned coco_ram_addr, coco_ram_bytes, coco_ram_min, coco_ram_max;
static unsigned long long coco_ram_samples;
static unsigned coco_ram_free(void) {
 unsigned free=0;
 for(unsigned n=0;n<coco_ram_bytes;n++) {
  unsigned v=coco_profile_machine->read_byte(coco_profile_machine,coco_ram_addr+n,0);
  for(unsigned bit=0;bit<8;bit++) if(!(v & (1u<<bit))) free++;
 }
 return free;
}
static void coco_ram_sample(void) {
 unsigned free=coco_ram_free();
 if(free<coco_ram_min)coco_ram_min=free;
 if(free>coco_ram_max)coco_ram_max=free;
 coco_ram_samples++;
}
void coco_stack_observe(unsigned sp) {
 if (!coco_profile_active && !coco_ram_active) return;
 struct debug_target *target = coco_profile_machine->debug.target;
 unsigned pc=DELEGATE_CALL(target->reg_part[8]->get_register,target->reg_num[8]);
 int in_code=!coco_code_active || (pc>=coco_code_lo && pc<coco_code_hi);
 /* L1 allocation bitmap is only changed by kernel code. Sample each
    kernel instruction, including transient allocations, without guest clocks. */
 if(coco_ram_active && (!coco_code_active || !in_code)) coco_ram_sample();
 if(!coco_profile_active || !in_code)return;
 if (coco_profile_init >= 0) {
  const struct debug_part *part = target->reg_part[coco_profile_init];
  unsigned init = DELEGATE_CALL(part->get_register, target->reg_num[coco_profile_init]);
  if (!(init & 1)) return;
  /* The kernel switches task MMU before restoring the user stack. Its
     common top-page instructions are outside the default user interval.
     An explicitly validated module range may contain user code above $e000. */
  if (!coco_code_active && pc >= 0xe000) return;
  unsigned char pages[16];
  if (debug_get_register_composite(target,coco_profile_page,16,pages)!=16) return;
  if ((pages[8]&63)!=coco_profile_bank) return;
 }
 if (sp<coco_profile_min) coco_profile_min=sp;
 if (sp>coco_profile_max) coco_profile_max=sp;
 if (sp<coco_profile_lo || sp>coco_profile_hi) coco_profile_bad=1;
 coco_profile_observations++;
}
'''
COMMAND=r'''
 } else if (0 == strcmp(cmd, "stack")) {
  unsigned lo,hi;int init,page,bank;
  if (0==strcmp(args,"version")) {
   sprintf(reply,"coco-stack-v1\n");
  } else if (sscanf(args,"start %x %x %d %d %d",&lo,&hi,&init,&page,&bank)==5 && lo<=hi && hi<65536 &&
    (init==-1 || (init>=0 && page>=0 && (unsigned)init<gip->machine->debug.target->nregs &&
     (unsigned)page<gip->machine->debug.target->nregs && bank>=0 && bank<64))) {
   coco_profile_lo=lo;coco_profile_hi=hi;coco_profile_init=init;coco_profile_page=page;coco_profile_bank=bank;
   coco_profile_min=65535;coco_profile_max=0;coco_profile_observations=0;coco_profile_bad=0;
   coco_profile_active=1;coco_code_active=0;
  } else if (sscanf(args,"code %x %x",&lo,&hi)==2 && lo<hi && hi<=65536) {
   coco_code_lo=lo;coco_code_hi=hi;coco_code_active=1;
  } else if (0==strcmp(args,"stop")) {
   coco_profile_active=0;
   sprintf(reply,"%u %u %llu %u\n",coco_profile_min,coco_profile_max,coco_profile_observations,coco_profile_bad);
  } else sprintf(reply,"error: stack command\n");
 } else if (0 == strcmp(cmd, "ram")) {
  unsigned addr,bytes;
  if(sscanf(args,"start %x %u",&addr,&bytes)==2 && bytes>0 && bytes<=256 && addr+bytes<=65536) {
   coco_ram_addr=addr;coco_ram_bytes=bytes;coco_ram_min=65535;coco_ram_max=0;coco_ram_samples=0;
   coco_ram_active=1;coco_ram_sample();
  } else if(0==strcmp(args,"stop")) {
   coco_ram_sample();coco_ram_active=0;
   sprintf(reply,"%u %u %llu %u\n",coco_ram_min,coco_ram_max,coco_ram_samples,coco_ram_free());
  } else sprintf(reply,"error: ram command\n");
'''


def patch(source, input_changes=None):
 result=dict(input_changes or {})
 p='src/gdb.c'
 old,text=result.get(p, ((source/p).read_text(),)*2)
 anchor='struct gdb_interface_private {'
 assert text.count(anchor)==1;text=text.replace(anchor,OBSERVER+'\n'+anchor)
 anchor='\tgip->machine = m;';assert text.count(anchor)==1
 text=text.replace(anchor,anchor+'\n\tcoco_profile_machine = m;')
 anchor='\t} else if (0 == strcmp(cmd, "trace")) {';assert text.count(anchor)==1
 text=text.replace(anchor,COMMAND+'\t} else if (0 == strcmp(cmd, "trace")) {')
 result[p]=(old,text)
 p='src/mc6809/mc6809.c';text=(source/p).read_text();old=text
 anchor='static void instruction_posthook(struct MC6809 *cpu);';assert text.count(anchor)==1
 text=text.replace(anchor,'extern void coco_stack_observe(unsigned sp);\n'+anchor)
 anchor='\t\t\t\tDELEGATE_SAFE_CALL(cpu->instruction_hook, REG_PC);';assert text.count(anchor)==1
 text=text.replace(anchor,'\t\t\t\tcoco_stack_observe(REG_S);\n'+anchor)
 result[p]=(old,text)
 return result


def main():
 p=argparse.ArgumentParser(__doc__);p.add_argument('--source',type=Path,default=Path('~/xroar/src').expanduser());p.add_argument('--jobs',type=int,default=4);p.add_argument('--with-input',action='store_true',help='also enable deterministic keyboard and drive swapping');args=p.parse_args()
 input_changes = None
 if args.with_input:
  from setup_input_devices import patch as input_patch
  input_changes = input_patch(args.source)
 changes=patch(args.source, input_changes)
 name = 'xroar-stack-input' if args.with_input else 'xroar-stack'
 out=ROOT/'build'/name;src=out/'source';build=out/'build';prefix=ROOT/'.tools'/name
 digest=hashlib.sha256(''.join(after for _,after in changes.values()).encode()).hexdigest()
 binary=prefix/'bin/xroar';stamp=out/'fingerprint'
 if binary.exists() and stamp.exists() and stamp.read_text()==digest:print(binary);return
 out.mkdir(parents=True,exist_ok=True);shutil.copytree(args.source,src,dirs_exist_ok=True,ignore=shutil.ignore_patterns('.git','*.o','.deps','autom4te.cache'))
 diff=[]
 for name,(before,after) in changes.items():
  (src/name).write_text(after)
  diff.extend(difflib.unified_diff(before.splitlines(True),after.splitlines(True),fromfile='a/'+name,tofile='b/'+name))
 patch_file = (out if args.with_input else ROOT/'patches')/'xroar-stack-profiler.patch'
 patch_file.write_text(''.join(diff))
 build.mkdir(exist_ok=True)
 with (out/'build.log').open('w') as log:
  for cmd in [[str(src/'configure'),'--prefix='+str(prefix),'--enable-gdb-target','--without-gtk2','--without-gtk3','--without-alsa','--without-pulse'],['make','-j'+str(args.jobs)],['make','install']]:subprocess.run(cmd,cwd=build,stdout=log,stderr=log,check=True)
 stamp.write_text(digest)
 (out/'manifest.json').write_text(json.dumps(dict(source=str(args.source),source_changes_sha256=digest,patch_sha256=hashlib.sha256(patch_file.read_bytes()).hexdigest(),binary=str(binary),binary_sha256=hashlib.sha256(binary.read_bytes()).hexdigest()),indent=2)+'\n')
 print(binary)


if __name__=='__main__':main()
