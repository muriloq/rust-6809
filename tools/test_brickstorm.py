#!/usr/bin/env python3
"""Boot the actual packaged all-RAM disk and inspect SG24 pages and input."""
import argparse, json, os, hashlib, math
from pathlib import Path
from coco import CoCo
from smoke import symbols
from std_disk_gate import prepare,release
from ebdt_disk import read_files,disk_image
from bench_measure import monitor,ticks,delta_cycles,MASTER_HZ
ROOT=Path(__file__).resolve().parents[1]
def main():
 parser=argparse.ArgumentParser(__doc__)
 parser.add_argument('--opening-input',choices=['space','right-fire'],default='space')
 parser.add_argument('--output',type=Path,default=ROOT/'build/brickstorm',help='Directory containing a copy of the packaged release and matching maps')
 parser.add_argument('--trace-gameplay',action='store_true',help='Separate replay: trace only the eight sampled gameplay frames')
 parser.add_argument('--trace-opening',action='store_true',help='Separate replay: trace eight opening fields')
 args=parser.parse_args()
 out=args.output.resolve();os.environ.setdefault('XROAR',str(ROOT/'.tools/xroar-input/bin/xroar'))
 labels=symbols(out/'target/program.map');report={'trace_replay':args.trace_gameplay or args.trace_opening}
 # The shared runner types RUN TEST; this probe-only wrapper runs the real renamed entry.
 disk=out/'probe.dsk';files=read_files(prepare((out/'brstorm.dsk').read_bytes(),entry='BRSTORM.BAS'))
 disk.write_bytes(disk_image([(n,f['type'],f['ascii'],f['data'])for n,f in files.items()]+[('TEST.BAS',0,255,b'10 RUN \"BRSTORM\"\r')]))
 with CoCo(disk,out/'xroar.log',pseudo_regs=True)as m:
  r=m.remote;r.sock.settimeout(30);release(r)
  intro=symbols(out/'intro.map');r.until(intro['brickstorm_opening'])
  press='input key 32 1' if args.opening_input=='space' else 'input buttons 1'
  release_input='input reset' if args.opening_input=='space' else 'input buttons 0'
  monitor(r,press);r.until(intro['brickstorm_opening_field'])
  bitmap=(ROOT/'examples/brickstorm/generated/opening.bin').read_bytes()
  assert r.read(0xfe0,len(bitmap))==bitmap
  reserved_before=r.read(0xc00,512)
  phases=[];opening_ticks=[ticks(r)]
  if args.trace_opening:monitor(r,'trace 1')
  for _ in range(8):
   r.until(intro['brickstorm_opening_field']);phases.append(r.read(intro['brickstorm_opening_delay'],1)[0]);opening_ticks.append(ticks(r))
  assert phases==[71,68]*4,phases
  if args.trace_opening:monitor(r,'trace 0')
  report['opening_field_cycles']=[delta_cycles(a,b)for a,b in zip(opening_ticks,opening_ticks[1:])]
  # Holding the opening input must not skip the cover. Release, then press.
  monitor(r,release_input)
  for _ in range(2):r.until(intro['brickstorm_opening_field'])
  trace=os.environ.get('TINY_RASTER_TRACE')
  if trace:
   raw=Path(trace).read_bytes();record=777;field=record*192;matched=[]
   for start in range(0,len(raw)-field+1,record):
    if raw[start]!=0:continue
    rows=b''.join(raw[j+record-32:j+record]for j in range(start,start+field,record))
    for phase in (0,1):
     if rows==bitmap[phase*32:(phase+192)*32]:matched.append(phase)
   matched=matched[-8:]
   assert len(matched)>=6 and all(a!=b for a,b in zip(matched,matched[1:])),matched
   assert set(matched)=={0,1},matched
   report['opening_full_raster_phase_offsets']=matched
  monitor(r,press);r.until(labels['std_banked_start']);monitor(r,release_input)
  assert ((r.registers()['sam']>>3)&127)*512==0x4a00
  assert r.read(0x4a00,512)==bytes([128])*512
  assert r.read(0xc00,512)==reserved_before
  report['reserved_below_framebuffers_unchanged']='PASS'
  report['black_handoff_before_game']='PASS'
  report['opening_input']=args.opening_input
  report['opening_fresh_press_and_alternating_fields']='PASS'
  print('waiting for coco_main',flush=True);r.until(labels['coco_main']);assert ((r.registers()['sam']>>3)&127)*512==0x4a00;print('entered coco_main',flush=True);entry=r.registers();ret=int.from_bytes(r.read(entry['s'],2),'big');irq_before=r.read(0x10c,3);pia_before=[r.read(a,1)[0]&63 for a in [0xff01,0xff03,0xff21,0xff23]]
  if 'BRICKSTORM_GAME_ADDRESS'in labels:
   # Metadata reuses the opening's handoff page only after video selects a
   # complete gameplay page. Check actual CPU writes, including any compiler
   # reordering, rather than inferring safety from source statement order.
   assert r.command('Z2,4a00,200')=='OK'
   assert r.command('c')=='S05'
   assert ((r.registers()['sam']>>3)&127)*512==0x0e00,'handoff memory reused while visible'
   assert r.command('z2,4a00,200')=='OK'
   report['handoff_reclaimed_only_after_page_switch']='PASS'
  r.until(labels['brickstorm_frame']);print('ready frame',flush=True);monitor(r,'input reset')
  assert r.registers()['sam']&0x1800==0,'SAM is not fixed slow'
  marker=labels['brickstorm_frame'];assert r.read(marker,3)==b'\x8e\x4c\x8f','unexpected calibration instruction'
  calibration=ticks(r);r.command('s');assert delta_cycles(calibration,ticks(r))==3
  report['calibration']='LDX immediate = 3 CPU cycles; 16 master ticks per CPU cycle'
  # Complete the partly stepped frame before beginning frame-entry intervals.
  r.until(labels['brickstorm_frame'])
  report['frame_entry_sp']=r.registers()['s']
  assert r.read(0xe00,6144)==r.read(0x2600,6144)
  bottom=r.read(0xe00+188*32,128)
  def frame(round_start=False,sample_kind='ready'):
   t=ticks(r);assert r.command('Z2,e00,3000')=='OK'
   r.until(labels['brickstorm_simulated']);sim=ticks(r);r.command('z2,e00,3000')
   front=((r.registers()['sam']>>3)&127)*512;assert r.command(f'Z2,{front:x},1800')=='OK'
   if round_start:
    phrase=[];fields_before=int.from_bytes(r.read(labels['brickstorm_fields'],2),'big')
    for index,(name,hz)in enumerate([('D4',293.6648),('E4',329.6276),('C4',261.6256),('C3',130.8128),('G3',195.9977)]):
     r.until(labels['brickstorm_round_tone']);registers=r.registers()
     parameters=r.read(registers['x'],3);periods=int.from_bytes(parameters[1:],'big')
     tone_return=int.from_bytes(r.read(registers['s'],2),'big');tone_start=ticks(r)
     if index==0:
      assert r.command('Z2,ff20,1')=='OK'
      values=[]
      for _ in range(16):
       assert r.command('c').startswith(('S05','T05'))
       values.append(r.read(0xff20,1)[0]&252)
      assert r.command('z2,ff20,1')=='OK'
      assert values==[0,64,128,192,252,192,128,64]*2,values
      report['round_start_triangle_dac']='PASS'
     r.until(tone_return);cycles=delta_cycles(tone_start,ticks(r))
     seconds=cycles/(MASTER_HZ/16);measured_hz=periods/seconds
     phrase.append(dict(note=name,hz=measured_hz,duration_seconds=seconds))
     assert abs(measured_hz/hz-1)<.02,(name,measured_hz,hz)
    assert abs(phrase[2]['hz']/phrase[3]['hz']-2)<.04,phrase
    beat=60/66
    assert all(abs(note['duration_seconds']-beat)<.012 for note in phrase[:4]),phrase
    assert abs(phrase[4]['duration_seconds']-4*beat)<.025,phrase
    assert max(note['duration_seconds']for note in phrase[:4])-min(note['duration_seconds']for note in phrase[:4])<.01,phrase
    report['round_start_bpm']=66
    fields=(int.from_bytes(r.read(labels['brickstorm_fields'],2),'big')-fields_before)&65535
    assert 430<=fields<=443,fields
    report['round_start_fields']=fields;report['round_start_phrase']=phrase
   # Every other frame must skip the phrase, including a held Space key.
   r.breakpoint(labels['brickstorm_round_tone'])
   try:r.until(labels['brickstorm_drawn'])
   finally:r.breakpoint(labels['brickstorm_round_tone'],False)
   draw=ticks(r);r.command(f'z2,{front:x},1800')
   assert r.read(0xe00+188*32,128)==bottom;assert r.read(0x2600+188*32,128)==bottom
   r.until(labels['brickstorm_frame']);end=ticks(r)
   report.setdefault('stages',[]).append({'sample_kind':'serve' if round_start else sample_kind,'simulation_cycles':delta_cycles(t,sim),'render_audio_cycles':delta_cycles(sim,draw),'sync_cycles':delta_cycles(draw,end),'total_cycles':delta_cycles(t,end)})
   return delta_cycles(t,end)
  def paddle_sample(data,x,y):
   byte=data[y*32+x//8]
   return 8|((byte>>4)&7)if byte&(8 if x%8==0 else 4)else 0
  monitor(r,'input axis 0 0 65535')
  initial=r.read(0xe00,6144)
  for base in (0xe00,0x2600):
   wall=r.read(base,6144)
   for y in range(16,192):
    for pair in (range(32)if y<20 else(0,31)):
     phase=(pair*2+y)%5
     expected=0xa0|(0 if phase==0 else 10)|(0 if phase==4 else 5)
     assert wall[y*32+pair]==expected,('blue patterned wall',base,pair,y)
  report['blue_walls_original_pattern']='PASS'
  edges=[[paddle_sample(initial,104+i*4,y)for i in range(4)]for y in range(174,187)]
  # Inactive analog must ignore the unplugged/high axis before the first fire.
  r.until(labels['brickstorm_joystick'])
  sample_return=int.from_bytes(r.read(r.registers()['s'],2),'big')
  r.until(sample_return);assert r.registers()['x']==0,'Unplugged axis activated movement'
  frame(sample_kind='stage');monitor(r,'input axis 0 0 32767')
  report['inactive_joystick_no_drift']='PASS'
  monitor(r,'input buttons 1');report['stage_frame_cycles']=frame(sample_kind='stage');monitor(r,'input buttons 0')
  for _ in range(30):
   frame(sample_kind='stage');visible=((r.registers()['sam']>>3)&127)*512;data=r.read(visible,6144)
   tips=[x for x in range(8,248,4)if paddle_sample(data,x,180)==13]
   assert tips[0]==104 and tips[-1]==148,tips
  report['stage_normal_width_without_preview']='PASS'
  report['simulation_video_write_guard']='PASS'
  report['visible_page_write_guard']='PASS'
  report['bottom_four_scanlines']='STABLE IN BOTH PAGES'
  report['ready_frame_cycles']=frame()
  # Independent physical-shape oracle for the stationary ready pose. This
  # checks the actual MC6809-generated stores, not only the host renderer.
  def ready_pose(center):
   visible=((r.registers()['sam']>>3)&127)*512
   data=r.read(visible,6144);assert all(v&128 for v in data)
   for y in range(161,187):
    for column in range(2,62):
     x=column*4;expected=False;color=None
     if 161<=y<171:
      if x in ((center-4,center)if y in (161,170)else(center-8,center-4,center,center+4)):expected=True;color=4
     if 174<=y<=186:
      extent=18+math.isqrt(36-(y-180)**2)
      if center-extent+1<=x+2<=center+extent-1:
       row=y-174;left=center-24;sample=x-left+2;distance=min(sample,48-sample)
       if 12<=distance<16:expected=False
       elif distance>=16:
        metal=[0,15,15,15,10,5,10,5,10,5,10,0,0][row]
        expected=bool(metal&(10 if distance&4==0 else 5));color=4
       else:
        expected=True;color=5 if row==6 else [3,7,7,4,7,7,3,3,3,7,3,3,3][row]
     byte=data[y*32+column//2];on=bool(byte&(8 if column%2==0 else 4))
     assert on==expected,(center,x,y,byte,expected)
     if on:assert (byte>>4)&7==color
   return data
  data=ready_pose(128)
  report['ready_samples']=[frame(sample_kind='ready_stationary')for _ in range(8)]
  report['compiled_sprite_shape_oracle']='PASS';report['paddle_reference_palette_and_silver_dither']='PASS'
  report['ball_rounded_four_by_ten_logical_pixels']='PASS'
  # Exclude rainbow bonus bricks, whose eighth scanline remains lit.
  colors=set()
  for row in range(12):
   for column in range(14):
    start=(24+row*8)*32+2+column*2
    if data[start]&15 and not data[start+7*32]&15:colors.add((data[start]>>4)&7)
  assert colors==set(range(8)),colors
  report['stage_one_ordinary_brick_colors']=sorted(colors)
  for key,center in [(120,136),(122,128)]:
   monitor(r,f'input key {key} 1');frame();monitor(r,'input reset');ready_pose(center)
  monitor(r,'input key 120 1');monitor(r,'input key 122 1');frame();monitor(r,'input reset');ready_pose(128)
  report['paddle_two_sg24_pixel_steps_and_opposed_keys']='PASS'
  for axis,center in [(0,120),(32767,120),(65535,128),(32767,128),(25*1024,128),(39*1024,128)]:
   monitor(r,f'input axis 0 0 {axis}');frame();ready_pose(center)
  # Keyboard takes priority over an analog deflection; opposing keys cancel.
  monitor(r,'input axis 0 0 0');monitor(r,'input key 120 1');frame();ready_pose(136)
  monitor(r,'input key 122 1');frame();ready_pose(136)
  monitor(r,'input reset');monitor(r,'input axis 0 0 65535');monitor(r,'input key 122 1');frame();ready_pose(128)
  monitor(r,'input reset');monitor(r,'input axis 0 0 32767')
  report['right_joystick_left_neutral_right_and_keyboard_priority']='PASS'


  # Independent SG24 decoding to a portable screenshot.
  palette=[(0,220,0),(255,255,0),(0,64,255),(255,0,0),(255,255,255),(0,255,255),(255,0,255),(255,128,0)]
  def screenshot(name,pixels):
   image=bytearray()
   for y in range(192):
    for x in range(256):
     b=pixels[y*32+x//8];on=b&(8 if x%8<4 else 4);image.extend(palette[(b>>4)&7]if on else(0,0,0))
   (out/name).write_bytes(b'P6\n256 192\n255\n'+image)
  screenshot('ready.ppm',data)
  monitor(r,'input buttons 1');report['round_start_cycles']=frame(round_start=True);frame(sample_kind='held_fire');monitor(r,'input buttons 0');monitor(r,'input reset');report['play_transition_cycles']=frame(sample_kind='transition');report['play_samples']=[];positions=[];counts=[]
  if args.trace_gameplay:monitor(r,'trace 1')
  for _ in range(8):
   report['play_samples'].append(frame(sample_kind='gameplay'))
   visible=((r.registers()['sam']>>3)&127)*512;pixels=r.read(visible,6144)
   white=[(column*4,y)for y in range(120,174)for column in range(2,62)if (pixels[y*32+column//2]>>4)&7==4 and pixels[y*32+column//2]&(8 if column%2==0 else 4)]
   assert len(white)==36,white
   x=min(p[0]for p in white);y=min(p[1]for p in white)
   assert (x-120)%4==0 and (y-161)%4==0,(x,y)
   counts.append(len(white))
   positions.append((x,y))
  if args.trace_gameplay:monitor(r,'trace 0')
  assert len(set(positions))>1,positions
  assert counts==[36]*8,('single rendered ball',counts)
  report['initial_ball_white_cells']=counts
  report['one_ball_on_first_serve']='PASS'
  report['ball_grid_positions']=positions;report['ball_four_by_four_pixel_display_grid']='PASS'
  report['play_frame_cycles']=max(report['play_samples'])
  monitor(r,'input key 81 1');r.until(ret);report['basic_return']=r.registers()['x']==0;assert r.read(0x10c,3)==irq_before;assert [r.read(a,1)[0]&63 for a in [0xff01,0xff03,0xff21,0xff23]]==pia_before;report['irq_and_pia_restored']='PASS'
  report['integration']='PASS' if report['basic_return']else 'FAIL'
  report['performance_30hz']='PASS' if max(report['ready_frame_cycles'],report['play_frame_cycles'])<=29830 else 'FAIL'
  report['disk_sha256']=hashlib.sha256((out/'brstorm.dsk').read_bytes()).hexdigest()
 for name in ['verification.json','manifest.json']:
  path=out/name
  if path.exists():
   record=json.loads(path.read_text());v=record.get('verification',record);v['emulator']=report['integration'];v['performance_30hz']=report['performance_30hz'];path.write_text(json.dumps(record,indent=2)+'\n')
 (out/'emulator-verification.json').write_text(json.dumps(report,indent=2)+'\n');print({k:v for k,v in report.items() if k!='stages'})
if __name__=='__main__':main()
