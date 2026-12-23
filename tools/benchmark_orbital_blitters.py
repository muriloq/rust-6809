#!/usr/bin/env python3
"""Paired full-game PMODE3/4 sprite-blitter comparison with byte-exact screens."""
import argparse,datetime,hashlib,json,os,statistics
from pathlib import Path
from bench_measure import MASTER_HZ,TICKS_PER_CYCLE,delta_cycles,ticks
from coco import CoCo
from smoke import symbols
from std_disk_gate import prepare,release
from test_orbital_patrol import REFILL,WAVE,Session,key,front
ROOT=Path(__file__).resolve().parents[1]
CPU_HZ=MASTER_HZ/TICKS_PER_CYCLE

def state(frame):
    data=bytearray(frame)
    for at in [18,19,31,39,40,41,42,48,49]:data[at]=0
    return bytes(data)

def calibrate(remote):
    # Run one NOP in unused cache guard RAM, then restore memory and PC.
    registers=remote.registers();assert registers['sam']&0x1800==0
    saved=remote.read(0x44f0,1);remote.write(0x44f0,b'\x12');remote.set_register('pc',0x44f0)
    try:
        before=ticks(remote);remote.command('s');assert delta_cycles(before,ticks(remote))==2
        assert remote.registers()['pc']==0x44f1
    finally:
        remote.write(0x44f0,saved);remote.set_register('pc',registers['pc'])

def execute(build,out,cap,frames,golden=None):
    labels=symbols(build/'game/program.map');manifest=json.loads((build/'manifest.json').read_text());disk=out/f"{manifest['mode']}-{manifest['sprite_backend']}-cap{cap}.dsk";disk.write_bytes(prepare((build/'orbital-patrol.dsk').read_bytes()));samples=[];images=[];states=[]
    with CoCo(disk,disk.with_suffix('.log'),pseudo_regs=True)as machine:
        r=machine.remote;r.sock.settimeout(60);release(r);r.until(labels['_start']);game=Session(r,labels,16);game.presented();calibrate(r);game.pulse(32);refill=game.wait(REFILL)
        r.write(int.from_bytes(refill[39:41],'big'),b'\x09');r.write(int.from_bytes(refill[41:43],'big'),bytes([cap]));frame=game.wait(WAVE);assert frame[2]==10 and frame[24]==1
        canary=bytes(range(0xa0,0xb0));r.write(0x44f0,canary);key(r,32)
        for update in range(frames):
            if update%18==0:
                direction=update//18%2;key(r,(122,120)[direction-1],0);key(r,(122,120)[direction])
            assert r.registers()['sam']&0x1800==0
            start=ticks(r);r.until(labels['orbital_drawing']);drawing=ticks(r);visible=front(r);assert r.command(f'Z2,{visible:x},1800')=='OK'
            try:r.until(labels['orbital_blits_finished'])
            finally:r.command(f'z2,{visible:x},1800')
            drawn=ticks(r);frame=game.presented();end=ticks(r);assert frame[0]==WAVE;assert r.read(0x44f0,16)==canary,'private stack/cache guard overwritten'
            image=r.read(front(r),6144);normalized=state(frame)
            if golden:
                assert normalized==golden[1][update],f'game state diverged at frame {update}'
                if image!=golden[0][update]:
                    (out/f"{manifest['mode']}-cap{cap}-frame{update}-actual.bin").write_bytes(image);(out/f"{manifest['mode']}-cap{cap}-frame{update}-expected.bin").write_bytes(golden[0][update]);raise AssertionError(f'framebuffer diverged at frame {update}')
            images.append(image);states.append(normalized)
            samples.append(dict(frame=update,simulation_audio=delta_cycles(start,drawing),render=delta_cycles(drawing,drawn),sync_copy=delta_cycles(drawn,end),total=delta_cycles(start,end),enemies=frame[24]))
            if (update+1)%48==0:print(manifest['mode'],manifest['sprite_backend'],'cap',cap,'frames',update+1,flush=True)
    saturated=[s for s in samples if s['enemies']==cap];assert saturated,'workload did not reach requested enemy cap'
    summary={k:dict(mean=statistics.mean(s[k]for s in samples),median=statistics.median(s[k]for s in samples),p95=sorted(s[k]for s in samples)[(len(samples)*95-1)//100],max=max(s[k]for s in samples))for k in ['simulation_audio','render','sync_copy','total']}
    result=dict(clock_calibration='NOP = 2 CPU cycles; 16 master ticks per CPU cycle',panic_locations=manifest['panic_locations'],triangle_music=manifest['triangle_music'],mode=manifest['mode'],backend=manifest['sprite_backend'],cap=cap,frames=frames,peak_enemies=max(s['enemies']for s in samples),saturated_frames=len(saturated),mean_fps=CPU_HZ/summary['total']['mean'],saturated_fps=CPU_HZ/statistics.mean(s['total']for s in saturated),summary=summary,samples=samples,visible_page_watchpoint='PASS',stack_guard='PASS',paired_framebuffers='PASS'if golden else'reference',screen_sequence_sha256=hashlib.sha256(b''.join(images)).hexdigest(),normalized_state_sha256=hashlib.sha256(b''.join(states)).hexdigest(),disk_sha256=manifest['disk_sha256'],game_bytes=manifest['game_bytes'])
    (out/f"{manifest['mode']}-{manifest['sprite_backend']}-cap{cap}.json").write_text(json.dumps(result,indent=2)+'\n');return result,(images,states)

def main():
    p=argparse.ArgumentParser(__doc__);p.add_argument('--build-root',type=Path,default=ROOT/'build/orbital-blitter-ab-final');p.add_argument('--output',type=Path,default=ROOT/'build/orbital-blitter-ab-final/results');p.add_argument('--frames',type=int,default=145);p.add_argument('--caps',nargs='+',type=int,default=[2,5]);a=p.parse_args();assert a.frames>0 and all(2<=c<=5 for c in a.caps);out=a.output.resolve();out.mkdir(parents=True,exist_ok=False);os.environ['XROAR']=str(ROOT/'.tools/xroar-input/bin/xroar');records=[];builds={}
    for mode in ['pmode3','pmode4']:
        manifests=[json.loads((a.build_root/f'{mode}-{backend}'/'manifest.json').read_text())for backend in ['specialized','generic']]
        for backend,manifest in zip(['specialized','generic'],manifests):
            assert manifest['mode']==mode and manifest['sprite_backend']==backend
            builds[f'{mode}-{backend}']=manifest
        for field in ['mode','panic_locations','triangle_music','wavetable_music','square_music','wobble_opening','blitter_ab']:
            assert manifests[0][field]==manifests[1][field],f'unmatched configuration: {field}'
        assert all(m['blitter_ab']for m in manifests)
        for cap in a.caps:
            reference,golden=execute(a.build_root/f'{mode}-specialized',out,cap,a.frames);candidate,_=execute(a.build_root/f'{mode}-generic',out,cap,a.frames,golden);records.extend([reference,candidate]);print(mode,'cap',cap,'A FPS',reference['mean_fps'],'B FPS',candidate['mean_fps'],'render delta %',(candidate['summary']['render']['mean']/reference['summary']['render']['mean']-1)*100,flush=True)
            report=dict(date=datetime.date.today().isoformat(),builds=builds,configuration='release opt-level=s, fat LTO; triangle music; no Wobblemode opening; panic location metadata omitted in both variants to fit 64 KiB; gameplay and frame synchronization unchanged',source_sha256={str(f.relative_to(ROOT)):hashlib.sha256(f.read_bytes()).hexdigest()for f in [ROOT/'examples/orbital-patrol/src/blit.rs',ROOT/'examples/orbital-patrol/src/coco.rs',ROOT/'examples/brickstorm/src/bitmap.rs']},cpu_hz=CPU_HZ,workload='Full Wave 11, same frame-indexed held fire and alternating Z/X, caps 2/5; shift-cache policy, music, erasing, field synchronization and score overlay unchanged; B uses two interleaved row-expansion blits and constructs overlay masks inside the timed frame',comparison='every presented framebuffer byte and normalized game-state snapshot compared across paired runs',records=records)
            (out/'summary.json').write_text(json.dumps(report,indent=2)+'\n')
if __name__=='__main__':main()
