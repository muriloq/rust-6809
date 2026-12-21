#!/usr/bin/env python3
"""Console-window native tests: independent pixel oracle, reflow, cache, IRQ restore and timings."""
import argparse,hashlib,json,os,shutil
from pathlib import Path
from coco import CoCo
from bench_measure import monitor,ticks,delta_cycles
from smoke import symbols
from ebdt_disk import read_files
from console_window_oracle import GEOMETRY,LINES,View,geometry,expected,sample_rows
ROOT=Path(__file__).resolve().parents[1]
def main():
 p=argparse.ArgumentParser(__doc__);p.add_argument('--build',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--publish',action='store_true');p.add_argument('--storage',choices=['decb','hdbdos-floppy'],default='decb');p.add_argument('--firmware-rom',type=Path);p.add_argument('--options',default='1,2,3,4,5,6,7,8,9,10');a=p.parse_args();build=a.build.resolve();out=a.output.resolve();out.mkdir(parents=True,exist_ok=False)
 meta=json.loads((build/'manifest.json').read_text());disk=build/'console-viewer.dsk';files=read_files(disk.read_bytes());modes={m['mode']:m for m in meta['modes']};reports=[];timings=[];keyboard={}
 os.environ['XROAR']=str(ROOT/'.tools/xroar-input/bin/xroar')
 control=meta['memory']['control'];mailbox=meta['memory']['diagnostics'];base_font=meta['memory']['font'];stack_bottom=meta['memory']['stack_bottom']
 for option in map(int,a.options.split(',')):
  index=option-1 if option<=6 else(option-6)*2+5;phase=0;carry=False;outer_wrap=False;case=[]
  with CoCo(disk,out/f'option-{option}.log',a.storage,pseudo_regs=True,input_text=str(option)+'\r',firmware_rom=a.firmware_rom)as machine:
   r=machine.remote;r.sock.settimeout(90)
   def enter(index):
    state=meta['sizes'][index];labels=symbols(Path(modes[state['mode']]['path'])/'program.map');r.until(labels['coco_main']);entry=r.registers();entry['irq']=r.read(0x10c,3);entry['pia']=r.read(0xff03,1)[0]&0x3f;r.write(stack_bottom,b'\xa5'*32)
    start=int.from_bytes(r.read(0x19,2),'big');end=int.from_bytes(r.read(0x1b,2),'big');assert meta['memory']['basic_minimum']<=start<end<0x4c00;entry['basic_start']=start;entry['basic_program']=r.read(start,end-start);ret=int.from_bytes(r.read(entry['s'],2),'big')
    view=View(geometry(state['mode'],state['width'],state['columns']),carry);view.outer_wrap=outer_wrap
    return state,labels,entry,ret,view
   def screen_page():return ((r.registers()['sam']>>3)&0x7f)*512
   def frame(labels,state,view,event,release=True):
    r.until(labels['coco_viewer_begin'])
    old_page=screen_page()
    mode=state['mode']
    size=512 if mode=='native' else 6144 if mode in ('pmode4','pmode3') else 3072 if mode=='pmode2' else GEOMETRY[mode][0]//2*GEOMETRY[mode][1]
    old_front=r.read(old_page,size)
    start=ticks(r);r.until(labels['coco_viewer_end']);end=ticks(r)
    assert r.registers()['sam']&0x1800==0,'timing requires fixed slow SAM rate'
    cpu=delta_cycles(start,end);r.until(labels['coco_viewer_ready']);info=r.read(mailbox,24);g=view.g
    assert info[:4]==b'VIEW';assert tuple(info[4:10])==(g['columns'],g['rows'],g['cw'],g['ch'],g['x'],g['y']),(state,info.hex(),g)
    assert bool(info[10])==view.wrap and info[11]==view.x and int.from_bytes(info[12:14],'big')==view.y,(state,info.hex(),view.x,view.y,view.wrap)
    assert int.from_bytes(info[14:16],'big')==len(view.spans()),('visual rows',state,info.hex(),len(view.spans()))
    assert info[18]==1,'VSYNC swap was not used'
    assert tuple(info[19:23])==(view.focused,view.outer_x,view.outer_y,view.outer_wrap),(event,info.hex(),view.state())
    lowercase_and_bold=3 if state['width']>=6 else 0
    bitmap_attributes=12 if state['mode']!='native' else 0
    assert info[23]==16|bitmap_attributes|lowercase_and_bold,(state,info.hex())
    timings.append(dict(mode=state['mode'],pitch=state['width'],nominal_columns=state['columns'],event=event,cycles=cpu,drawn_cells=int.from_bytes(info[16:18],'big'),visible_cells=g['columns']*g['rows'],swap_synchronized=True,visible_page=screen_page()))
    if old_page is not None:
     assert screen_page() != old_page, 'completed frame was not presented on the other page'
     assert r.read(old_page, len(old_front)) == old_front, 'drawing touched visible bytes before the swap'
    (out/'timings.json').write_text(json.dumps(timings,indent=2)+'\n')
    check(state,view)
    r.until(labels['coco_basic_poll'])
    if release:settle(labels)
   def check(state,view):
    mode,pitch,columns=state['mode'],state['width'],state['columns'];font=files[f'F{min(pitch,6)}.BIN']['data'][5:-5]if pitch else b''
    assert r.read(stack_bottom,32)==b'\xa5'*32,'stack overwrote font/cache guard'
    if pitch:assert r.read(base_font,len(font))==font,'font cache overwritten'
    want=expected(mode,pitch,columns,view,phase,font);address=screen_page();actual=r.read(address,len(want))
    if actual!=want:
     (out/'actual.bin').write_bytes(actual);(out/'expected.bin').write_bytes(want)
     raise AssertionError((option,index,mode,phase,view.wrap,view.x,view.y,next((i,x,y)for i,(x,y)in enumerate(zip(actual,want))if x!=y)))
    if mode!='native':
     _,_,kind,sam,pia=GEOMETRY[mode];assert r.registers()['sam']&7==sam;css=8 if kind<2 and phase&(2 if kind==0 else 8)else 0;assert r.read(0xff22,1)[0]&0xf8==pia|css
    return actual
   def settle(labels):
    monitor(r,'input reset')
    for _ in range(64):
     end=int.from_bytes(r.read(r.registers()['s'],2),'big');r.until(end);value=r.registers()['b']
     r.until(labels['coco_basic_poll'])
     if value==0:return
    raise AssertionError('keyboard release was not observed')
   def key(labels,value,returns=False,ret=None,entry=None):
    monitor(r,f'input key {value} 1')
    r.until(labels['coco_viewer_click'])
    monitor(r,'input reset')
    if returns:
     r.until(ret);assert r.registers()['s']==entry['s']+2 and r.registers()['x']==0
     assert r.read(entry['basic_start'],len(entry['basic_program']))==entry['basic_program'],'BASIC program overwritten'
     assert r.read(0x10c,3)==entry['irq'],'IRQ vector not restored';assert r.read(0xff03,1)[0]&0x3f==entry['pia'],'PIA control not restored';assert r.registers()['cc']&0x50==entry['cc']&0x50,'interrupt masks not restored'
   def click_pulse(labels):
    entry=r.registers();ret=int.from_bytes(r.read(entry['s'],2),'big')
    ports=(0xff01,0xff03,0xff21,0xff23)
    before=[r.read(port,1)[0]&0x3f for port in ports]
    samples=[]
    r.breakpoint(ret)
    assert r.command('Z2,ff20,1')=='OK'
    try:
     for _ in range(8):
      assert r.command('c').startswith(('S05','T05'))
      if r.registers()['pc']==ret:break
      if r.read(0xff21,1)[0]&4 and r.read(0xff23,1)[0]&8:
       samples.append((r.read(0xff20,1)[0]>>2,ticks(r)))
     else:raise AssertionError('keyboard click did not return')
    finally:
     assert r.command('z2,ff20,1')=='OK'
     r.breakpoint(ret,False)
    high=next(at for value,at in samples if value==43)
    low=next(at for value,at in samples if value==21)
    assert [r.read(port,1)[0]&0x3f for port in ports]==before,'click left the audio mux enabled'
    duration=delta_cycles(high,low)
    assert 200<duration<4000,duration
    return duration
   count=2 if option==1 else 4 if 2<=option<=5 else 2
   for size_number in range(count):
    state,labels,entry,ret,view=enter(index);frame(labels,state,view,'initial')
    for _ in range(4 if state['mode']in('native','pmode2','pmode4')else 16):
     key(labels,67);phase=(phase+1)&255;frame(labels,state,view,'color_full_clear')
    # Short lines stay centered; only the long line changes with horizontal panning.
    for code in [76,72,74,75]:
     before=(view.x,view.y);key(labels,code);view.key(code)
     if (view.x,view.y)!=before:frame(labels,state,view,'pan')
     else:r.until(labels['coco_viewer_ready']);check(state,view);r.until(labels['coco_basic_poll']);settle(labels)
    if option==3 and size_number==0 and not view.wrap:
     # Physical Shift+Right/Left and Shift+Down/Up use both viewport dimensions.
     for code,event in [(93,'page_right'),(93,'page_right'),(21,'page_left'),
                        (21,'page_left'),(72,'left_at_start'),(91,'page_down'),(95,'page_up')]:
      before=(view.x,view.y);key(labels,code);view.key(code)
      if (view.x,view.y)!=before:frame(labels,state,view,event)
      else:r.until(labels['coco_viewer_ready']);check(state,view);r.until(labels['coco_basic_poll']);settle(labels)
     # Time repetition with a key that has no document action. Compare
     # rendered frames separately so repaint time is outside the timing check.
     monitor(r,'input key 65 1')
     presses=[]
     for press in range(3):
      r.until(labels['coco_viewer_click']);presses.append(ticks(r))
      if press==0:keyboard['click_half_pulse_cycles']=click_pulse(labels)
     initial,period=(delta_cycles(start,end)for start,end in zip(presses,presses[1:]))
     assert 250000<initial<400000 and 45000<period<80000,(initial,period)
     keyboard.update(initial_repeat_cycles=initial,repeat_period_cycles=period)
     monitor(r,'input reset');r.until(labels['coco_basic_poll']);settle(labels)
     monitor(r,'input key 9 1')
     for press in range(3):
      r.until(labels['coco_viewer_click']);view.key(9)
      frame(labels,state,view,'held_right',release=press==2)
    if option==7 or (option in (1,3,10) and size_number==0):
     if option==7:
      for word_wrap in (False,True):
       cells=sample_rows(view.g,False,word_wrap)
       bold=''.join(chr(code)for _,_,code,style in cells if style==1)
       lowercase_rows={y for _,y,c,style in cells if style==0 and (y>=view.g['oy']+view.g['rows'])}
       assert bold=='Negrito: ÁÉÍÓÚ ãõç',state
       assert len(lowercase_rows)==(2 if word_wrap else 1),state
     original_wrap=view.wrap
     expected_outer_wrap=not view.outer_wrap
     for code,event in [(12,'focus_outer'),(87,'outer_wrap'),(9,'outer_right'),(74,'outer_down'),
                        (12,'focus_window'),(9,'window_right'),(12,'focus_outer_again'),
                        (8,'outer_left'),(94,'outer_up'),(12,'focus_window_again')]:
      key(labels,code);view.key(code)
      # The inner document may already be wrapped on a subsequent font.
      if event=='window_right' and view.wrap:
       r.until(labels['coco_viewer_ready']);check(state,view);r.until(labels['coco_basic_poll']);settle(labels)
      else:frame(labels,state,view,event)
     assert view.wrap==original_wrap and view.outer_wrap==expected_outer_wrap
    key(labels,87);view.toggle();frame(labels,state,view,'wrap_on'if view.wrap else'wrap_off')
    if option==3 and size_number==0 and view.wrap:
     for code,event in [(95,'wrapped_page_up'),(91,'wrapped_page_down'),(95,'wrapped_page_up')]:
      before=(view.x,view.y);key(labels,code);view.key(code)
      if (view.x,view.y)!=before:frame(labels,state,view,event)
      else:r.until(labels['coco_viewer_ready']);check(state,view);r.until(labels['coco_basic_poll']);settle(labels)
    for code in [74,74,75]:
     before=(view.x,view.y);key(labels,code);view.key(code)
     if (view.x,view.y)!=before:frame(labels,state,view,'wrapped_pan')
     else:r.until(labels['coco_viewer_ready']);check(state,view);r.until(labels['coco_basic_poll']);settle(labels)
    key(labels,87);view.toggle();frame(labels,state,view,'wrap_off'if not view.wrap else'wrap_on')
    image=check(state,view);(out/f'option-{option}-size-{size_number}.bin').write_bytes(image);case.append(dict(**state,phase=phase,geometry=view.g))
    if size_number+1<count:
     if not view.wrap:key(labels,87);view.toggle();frame(labels,state,view,'wrap_before_size')
     key(labels,83,True,ret,entry);assert r.read(control,2)==bytes([1,phase]);assert r.read(control+4,2)==bytes([1,view.outer_wrap]);carry=True;outer_wrap=view.outer_wrap
     index=1 if index==0 else(index+1 if index<4 else 1)if index<=4 else 11-index if index<=6 else 15-index if index<=8 else 19-index if index<=10 else 23-index if index<=12 else 27-index
    else:key(labels,81,True,ret,entry)
   assert r.read(control,2)==bytes([0,phase]);assert r.command(f'Z2,{control+6:x},1')=='OK';assert r.command('c')=='S05'and r.read(control+6,1)==b'Z','menu did not resume'
  reports.append(dict(option=option,status='PASS',sizes=case));print('Option',option,case[-1]['mode'],'pixels, frame, W, C, S, IRQ restore PASS',flush=True)
 report=dict(status='PASS',disk_sha256=hashlib.sha256(disk.read_bytes()).hexdigest(),checks=reports,timings=timings,keyboard=keyboard,retained_source_characters=sum(len(t)for t,_ in LINES),long_line_characters=len(LINES[0][0]),all_framebuffer_bytes_compared=True,continuous_and_dashed_underline=True,square_font_dots=True,only_5x7_bold_lowercase=True)
 (out/'summary.json').write_text(json.dumps(report,indent=2)+'\n');meta['status']='PASS';meta['verification']=str(out/'summary.json');(build/'manifest.json').write_text(json.dumps(meta,indent=2)+'\n')
 if a.publish:
  assert len(reports)==10
  for name in ['rust-coco-console-window.dsk','rust-coco-console-wrap-gap.dsk','rust-coco-console-arrows-wrap.dsk','rust-coco-console-modes.dsk','rust-coco-console-viewer.dsk','rust-coco-console-viewer-fixed.dsk']:
   target=ROOT/'build'/name
   if target.exists():shutil.copy2(target,target.with_suffix('.dsk.previous'))
   shutil.copyfile(disk,target)
 print(out/'summary.json')
if __name__=='__main__':main()
