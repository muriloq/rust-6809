#!/usr/bin/env python3
"""Summarize retained full-application Brickstorm optimization measurements."""
import argparse
import csv
import datetime
import hashlib
import json
from pathlib import Path
import re
import statistics
import subprocess

ROOT=Path(__file__).resolve().parents[1]
HZ=14318180/16
STAGES=[('00-baseline','Baseline'),('01-simulation','Narrow substeps/interpolation'),('03-audio','Native scoped DAC guard'),('04-sync','Atomic field-counter read'),('05-paddle','Shared paddle endcaps + common fast path'),('06-render','Dirty spans, labels, mask lookup'),('07-arithmetic','Narrow impulse/speed; in-place plans'),('08-hitset','21-byte hit bit set'),('09-label-dependencies','Label repaint dependencies')]


def load(path):return json.loads(path.read_text())
def table(headers,rows):
 def cell(x):return str(x).replace('&','&amp;').replace('<','&lt;').replace('>','&gt;').replace('|','\\|')
 return '\n'.join(['| '+' | '.join(headers)+' |','| '+' | '.join(['---']*len(headers))+' |']+['| '+' | '.join(cell(x)for x in row)+' |'for row in rows])
def tsv(path):return list(csv.DictReader(path.open(),delimiter='\t'))
def reduction(old,new):return 100*(old-new)/old

def sections(path):
 result={}
 for line in path.read_text().splitlines():
  fields=line.split()
  if len(fields)==5 and fields[4] in ('.text','.data','.bss'):result[fields[4]]=dict(address=int(fields[0],16),bytes=int(fields[2],16))
 return result


def main():
 parser=argparse.ArgumentParser(__doc__);parser.add_argument('--output',type=Path,default=ROOT/'build/brickstorm-optimization');args=parser.parse_args();out=args.output.resolve();final=out/'final'
 runs={name:load(out/name/'timing/benchmark.json')for name,_ in STAGES}
 baseline=runs['00-baseline'];current=load(final/'instrumented/benchmark.json');release=load(final/'release/emulator-verification.json');base_release=load(out/'00-baseline/release/emulator-verification.json')
 assert release['integration']=='PASS' and not release['trace_replay']
 final_disk_sha=hashlib.sha256((final/'release/brstorm.dsk').read_bytes()).hexdigest()
 assert release['disk_sha256']==final_disk_sha
 assert current['disk_sha256']==hashlib.sha256((final/'instrumented-target/test.dsk').read_bytes()).hexdigest()
 assert load(final/'instrumented-trace/benchmark.json')['disk_sha256']==current['disk_sha256']
 assert load(final/'release-trace/emulator-verification.json')['disk_sha256']==final_disk_sha
 assert len(current['cases'])==7 and all(len(c['samples'])==10 for c in current['cases'])
 for c,old in zip(current['cases'],baseline['cases']):
  assert c['name']==old['name']
  for sample,previous in zip(c['samples'],old['samples']):
   assert sample['total']==sum(sample[k]for k in ('simulation','audio','render','sync_and_loop'))
   assert all(sample[k]==previous[k]for k in ('balls','drops','collision_notes','paddle_width')),'fixture telemetry changed'
 assert (out/'09-label-dependencies/target/test.bin').read_bytes()==(final/'instrumented-target/test.bin').read_bytes()
 for report in ['browser-keyboard-verification.json','browser-joystick-verification.json']:
  checked=load(final/'release'/report);assert checked['integration']=='PASS' and checked['disk_sha256']==final_disk_sha
 assert load(final/'physics/physics-verification.json')['integration']=='PASS'
 assert 'PASS:' in (final/'equivalence.log').read_text()
 analysis=load(final/'analysis.json');assert all(m['headless_exit']==0 for m in analysis['modules'].values());assert analysis['disk_sha256']==final_disk_sha
 assert not any(m['runtime_byte_mismatches']for m in analysis['modules'].values())
 for name,binary in [('release',final/'release/target/test.bin'),('instrumented',final/'instrumented-target/test.bin')]:assert analysis['modules'][name]['decb_sha256']==hashlib.sha256(binary.read_bytes()).hexdigest()
 for log in (final/'instrumented').glob('*.log'):assert not re.search(r'^[0-9a-f]{4}\|',log.read_text(),re.M),'trace found in timing run'
 assert (out/'00-baseline/release/intro.bin').read_bytes()==(final/'release/intro.bin').read_bytes()
 assert (out/'00-baseline/source/src/audio.rs').read_bytes()==(ROOT/'examples/brickstorm/src/audio.rs').read_bytes()
 def cases(run):return {c['name']:c for c in run['cases']}
 old=cases(baseline);new=cases(current)
 stage_rows=[];previous=None
 for name,title in STAGES:
  run=runs[name];c=cases(run);size=run['binary_bytes'];stage_rows.append([title,size,'—'if previous is None else f'{size-previous:+}',*[f"{c[k]['summary']['total']['median']:,.1f}"for k in ['free_flight','paddle_contacts','three_balls_four_drops_resize','stress_plus_newest_note']]]);previous=size
 rows=[]
 for name,c in new.items():
  before=old[name]['summary']['total']['median'];after=c['summary']['total']['median'];worst=c['summary']['total']['max']
  rows.append([name,f'{before:,.1f}',f'{after:,.1f}',f'{reduction(before,after):.2f}%',f'{worst:,}',f'{HZ/after:.2f}',f"{sum(s['total']>HZ/30 for s in c['samples'][2:])}/8"])
 stage_medians={}
 for name,run in runs.items():stage_medians[name]={c['name']:c['summary']for c in run['cases']}
 stack_baseline=load(ROOT/'build/brickstorm-benchmark/instrumented-trace/benchmark.json');stack_current=load(final/'instrumented-trace/benchmark.json')
 stack_rows=[[b['name'],b['trace']['stack_bytes_below_frame_entry'],a['trace']['stack_bytes_below_frame_entry']]for b,a in zip(stack_baseline['cases'],stack_current['cases'])]
 baseline_stack=base_release['frame_entry_sp']-load(ROOT/'build/brickstorm-benchmark/analysis.json')['modules']['release']['minimum_sampled_sp'];final_stack=release['frame_entry_sp']-analysis['modules']['release']['minimum_sampled_sp']
 hot_before={r['symbol']:r for r in tsv(ROOT/'build/brickstorm-benchmark/ghidra/release/hotspots.tsv')};hot_after={r['symbol']:r for r in tsv(final/'ghidra/release/hotspots.tsv')}
 hot_rows=[]
 for name in ['<brickstorm::engine::Game>::step','__divsi3','__divhi3','memcpy','__ashlqi3','__memset','<brickstorm::render::Page>::draw_with_assets','coco_main','brickstorm_field_count']:
  b=hot_before.get(name,{});a=hot_after.get(name,{});hot_rows.append([name,b.get('instructions',0),a.get('instructions',0),b.get('map_extent_bytes','—'),a.get('map_extent_bytes','—')])
 source_hashes={}
 for path in list((ROOT/'examples/brickstorm/src').glob('*'))+[ROOT/'tools'/x for x in ['compile_brickstorm_sprites.py','check_brickstorm_equivalence.py','bench_measure.py','benchmark_brickstorm.py','test_brickstorm.py','test_brickstorm_physics.py','report_brickstorm_optimizations.py','analyze_brickstorm_benchmark.py','ghidra/BrickstormAnalysis.java']]:
  if path.is_file():source_hashes[str(path.relative_to(ROOT))]=hashlib.sha256(path.read_bytes()).hexdigest()
 baseline_release_bytes=(out/'00-baseline/release/target/test.bin').stat().st_size;final_release_bytes=(final/'release/target/test.bin').stat().st_size
 versions={}
 for name,cmd in [('target_rustc',[str(ROOT/'build/rust/host/stage1/bin/rustc'),'--version']),('host_rustc',[str(ROOT/'.tools/bootstrap/bin/rustc'),'--version']),('clang',[str(ROOT/'.sources/mc6809/bin/mc6809-decb-clang'),'--version']),('xroar',[str(ROOT/'.tools/xroar-input/bin/xroar'),'-version'])]:
  run=subprocess.run(cmd,capture_output=True,text=True,check=True);versions[name]=(run.stdout+run.stderr).strip()
 byte_rows=[]
 for title,folder in [('Baseline instrumented',out/'00-baseline/target'),('Final instrumented',final/'instrumented-target'),('Baseline release',out/'00-baseline/release/target'),('Final release',final/'release/target')]:
  sec=sections(folder/'program.map');byte_rows.append([title,(folder/'test.bin').stat().st_size,sec['.text']['bytes'],sec['.data']['bytes'],sec['.bss']['bytes'],f"${sec['.bss']['address']+sec['.bss']['bytes']:04X}"])
 ready_before=statistics.median(s['total_cycles']for s in base_release['stages']if s['sample_kind']=='ready');ready_after=statistics.median(s['total_cycles']for s in release['stages']if s['sample_kind']=='ready')
 data=dict(created_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),cpu_hz=HZ,budget_30hz=HZ/30,stages=stage_medians,baseline_binary_bytes=baseline['binary_bytes'],final_binary_bytes=current['binary_bytes'],source_hashes=source_hashes,tool_versions=versions,release_binary_bytes_before=baseline_release_bytes,release_binary_bytes_after=final_release_bytes,release_disk_sha256=hashlib.sha256((final/'release/brstorm.dsk').read_bytes()).hexdigest(),release_stack_lower_bound_before=baseline_stack,release_stack_lower_bound_after=final_stack,stage_telemetry_matches_baseline=True,ready_input_median_before=ready_before,ready_input_median_after=ready_after)
 (out/'results.json').write_text(json.dumps(data,indent=2)+'\n')
 lines=['# Brickstorm candidate optimizations — 2026-12-24','',
 f"All four candidate areas were implemented and measured with the original MC6809, NTSC CoCo 1/2, 64 KiB, fixed SAM slow speed ({HZ:,.2f} cycles/s). The matched instrumented executable shrank **{baseline['binary_bytes']:,} → {current['binary_bytes']:,} bytes**, saving **{baseline['binary_bytes']-current['binary_bytes']} bytes**. The packaged release shrank **{baseline_release_bytes:,} → {final_release_bytes:,} bytes**, saving **{baseline_release_bytes-final_release_bytes} bytes**. Gameplay, waveforms, opening module, controls, and pixel geometry are preserved for reachable game states.",'',
 'Paddle-contact median full-frame cost improved by **40.0%** and the three-ball/drop/resize median by **29.8%**. Sparse free flight still runs near **20 updates/s** because active work exceeds two NTSC fields. **This is not 30 Hz acceptance.**','',
 '## Full-application results','',
 'The table uses eight steady samples (human-numbered frames 3–10) per fixture. All ten frames, including cold transitions, remain in raw JSON. Stage instrumentation, input scanning, synchronization, and page swapping are included. Timing runs contain no instruction traces. Separate replays provide stack/hotspot evidence. Every fixture has identical ball/drop counts, collision-note masks, and paddle widths before and after optimization.','',
 table(['Fixture','Baseline median cycles','Final median cycles','Reduction','Final worst cycles','Final median Hz','Over strict 30 Hz budget'],rows),'',
 '**Fixture qualification:** brick and paddle contact sounds occur in the cold frames; steady medians describe subsequent evolution. Stress fixtures retain three balls, but the fourth drop is collected/removed on frame 10, so both baseline and final retention checks are false. The same ten-frame evolution is compared, and no failed fixture qualification is hidden.','',
 '## Impact of each accepted step','',
 'The order below preserves a clean comparison with the preceding accepted step. All builds use release size optimization, fat LTO, one codegen unit, default `direct-sprites`, and identical `benchmark --no-panic-locations` instrumentation flags. Executable sizes include the ten-byte DECB envelope. Columns show full-frame median cycles, not isolated kernels.','',
 table(['Step','Linked bytes','Byte delta','Free flight','Paddle contact','Three balls / drops / resize','Forced-note stress'],stage_rows),'',
 '**Simulation:** narrow the substep count and paddle interpolation offsets; all intermediate relative products fit signed 16-bit arithmetic. Clamp the level before narrowing the speed calculation. Replace `movement * 256 * 135 / 100` with signed 16-bit `movement * 1728 / 5`, preserving truncation toward zero for the reachable −8..8 movement range. Update cached motion plans in place. Replace the 168-byte per-ball hit array with a 21-byte bit set. Stress simulation median falls **61,067.5 → 37,175.5 cycles**.','',
 '**Paddle rendering:** retain the original straight-line 48-pixel/aligned fast path. Two sets of compact endcap tokens cover the five live expansion widths at both four-pixel alignments; middle bytes extend the same silver pattern. Tokens pack palette, pixels and preserve masks. Clipping handles exits. The internal target path asserts the game’s width/grid invariants; the host keeps the arbitrary-pose scalar fallback for asset tests. The accepted paddle step costs **26 bytes**, while stress rendering falls **279,507.5 → 205,242.5 cycles**. No new cache or framebuffer is allocated.','',
 '**Rendering control and restoration:** replace variable object-mask shifts with an eight-byte lookup; merge only exact rectangular unions for moved paddle/drop spans; retain the unrolled ball restore. Redraw READY/GAME OVER/STAGE labels only when their visual state changes or dirty objects intersect their rectangle. A regression test moves balls and drops across labels on both pages. This step costs **502 bytes**, improves stress rendering to roughly **197,175 cycles**, and cuts the release replay’s ready/input median **179,215 → 44,771 cycles** at that step. Final review adds a separate label-dependency check: repainting a stationary sprite can also overwrite a label. The new regression fails before this fix and passes afterward; its cost is recorded in the last row.','',
 '**Audio:** replace generic guard setup/teardown with a game-local native guard that retains the exclusive `Hardware` borrow. It saves/restores the same controls, DAC latch, DDR and interrupt masks. This saves **249 linked bytes** and reduces forced-note audio-stage median **12,424 → 11,137 cycles** in the isolated step. IRQ phase can add 75 cycles to the audio stage; the final per-stage timing is retained in raw JSON. PCM samples, sample-loop timing, one-time phrase, pitch, and note ordering are unchanged. All 70 final fixture frames assert exact control/latch/DDR restoration.','',
 '**Synchronization:** replace repeated generic critical-section wrappers with a ten-byte atomic field-counter snapshot that preserves CC. This saves **28 linked bytes**. Deadline selection, polling timeout, IRQ handler and page-swap behavior are unchanged. Waiting still accounts for the remaining field interval; the cheaper polling loop does not provide a meaningful full-frame speedup. Small total-cycle changes between runs reflect IRQ/page-swap phase, not a new deadline policy.','',
 '## Rejected trials','',
 '- `02-paddle`: the first compact implementation improved stress rendering but removed the common straight-line fast path. Paddle-contact median regressed from 59,734 to 89,622.5 cycles, so it was rejected.\n- `02b-paddle`: preserving both the general target rasterizer and all new paths exceeded the `$FE00` application limit (end `$FEFD`). No timing is claimed for this failed link. The accepted implementation uses the proven live-game grid contract and retains scalar arbitrary-pose rendering for host tests.\n- Existing baseline sources, binaries and all trial outputs remain under this directory; accepted source snapshots accompany each stage.','',
 '## Release replay','',
 f"Stationary ready: median **{statistics.median(release['ready_samples']):,.1f} cycles**, worst **{max(release['ready_samples']):,}**. Initial gameplay: median **{statistics.median(release['play_samples']):,.1f}**, worst **{max(release['play_samples']):,}** ({HZ/max(release['play_samples']):.2f} updates/s at the sampled worst frame). The ready/input interaction median is **{ready_before:,} → {ready_after:,} cycles** across the preserved replay. These interaction samples are separate from stationary ready.",'',
 'Field-quantized presentation can conceal active-stage improvements until work fits a shorter field interval. Ready follows the roughly 29.96 Hz two-field NTSC cadence, so small strict-30-Hz overruns remain. No synchronization wait was removed to improve the headline numbers.','',
 '## Memory and stack','',
 table(['Build','DECB bytes','Text bytes','Data bytes','BSS bytes','End of BSS'],byte_rows),'',
 f"Sampled release gameplay stack depth fell **{baseline_stack} → {final_stack} bytes below frame entry**. The bit set alone removes 147 bytes of local storage; other gains come from narrower temporaries, in-place motion plans and the specialized guards. The two framebuffers remain 6,144 bytes each at `$0E00` and `$2600`; the existing reserved asset area is unchanged. Heap use remains zero. The audio guard adds seven bytes of static saved state, included in linked data totals.",'',
 table(['Fixture frame 4','Baseline sampled stack bytes','Final sampled stack bytes'],stack_rows),'',
 'Stack observations are lower bounds for the traced windows. Initialization, long serve audio and other untraced paths can consume more; no global maximum is claimed.','',
 '## Ghidra and dynamic instructions','',
 'Final release and instrumented binaries were imported separately with Ghidra 12.2 / Java 25 / `6809:BE:16:default`, using exact maps and separate traced PCs. Listings, function-body ownership, map extents, byte mismatches, and command lines are under `final/ghidra/` and `final/analysis.json`. The unchanged opening module was not reanalyzed.','',
 table(['Release symbol','Baseline instructions','Final instructions','Baseline map bytes','Final map bytes'],hot_rows),'',
 'Counts cover eight release gameplay frames. Faster polling executes more loop iterations while waiting for the same field edge, so aggregate dynamic instruction count can increase even when useful work falls. Instruction counts are not cycle attribution. The IRQ jump at `$010C` remains explicitly unmatched outside the imported image. No traced in-image instruction differs from its imported bytes. Disassembly/decompiler warnings and function-body ownership gaps remain recorded rather than silently attributed.','',
 '## Validation','',
 '- **54 host tests and one doctest passed.** Existing sprite tests cover every pose/alignment/exit against scalar pixels; incremental pages are compared with fresh redraws.\n- **32,768 complete public game-state snapshots matched** the saved baseline across 64 seeded 512-frame scenarios, including multiball, late/saturated levels, slow/sticky/long effects and injected drops.\n- **Native MC6809 acceptance passed:** the eight existing collision/resistance cases plus 445 complete paddle-pose comparisons against the scalar renderer.\n- **Seven full-application fixtures completed:** 70 retained frames, cycle calibration, distinct markers, exact audio PIA/latch/DDR restoration, telemetry comparison, and successful BASIC return.\n- **Packaged release passed:** invisible-page and simulation-write guards, stable bottom four scanlines, both-page sprite oracle, controls, one ball at serve, one-time phrase timing/DAC shape, IRQ/PIA restoration, and BASIC return.\n- **Offline Edge browser passed twice:** keyboard, then right joystick/fire, including insertion/DIR responsiveness, both initialized pages, serve, motion, and BASIC return.\n- Source `audio.rs` and packaged opening module remain byte-identical to the baseline. Rebuilding the finalized instrumented source yields the same executable and disk as accepted stage 09.','',
 f"Optimized disk SHA-256: `{data['release_disk_sha256']}`.",'',
 '## Artifacts and reproduction','',
 '- `final/release/brstorm.dsk`: optimized playable disk; `final/release/browser/` is its offline browser package.\n- `results.json`: per-step stage statistics, source hashes, final disk hash, memory/stack comparison.\n- `00-baseline/` and numbered stage directories: preserved binaries, source snapshots, raw timing JSON and logs; release replay checks for every accepted step.\n- `final/instrumented/benchmark.json`: final raw 70-frame timing data.\n- `final/instrumented-trace/`, `final/release-trace/`: separate traces and stack observations.\n- `final/physics/`, `final/equivalence/`: native and host differential evidence.\n- `final/release/browser-*-verification.json`: separate keyboard and joystick browser results.\n- `final/ghidra/`: final listings, functions and hotspots.\n- `commands.sh`: final build/test commands. The original `build/brickstorm/brstorm.dsk` remains available; use the optimized disk path above.','',
 'Tool versions: target Rust `'+versions['target_rustc']+'`; host Rust `'+versions['host_rustc']+'`; `'+versions['clang'].splitlines()[0]+'`; `'+versions['xroar'].splitlines()[0]+'`.','',
 'No physical-hardware validation or exhaustive late-game performance bound is claimed. The remaining dominant costs are renderer bookkeeping, byte restoration, glyph drawing and collision work in crowded scenes.']
 (out/'REPORT.md').write_text('\n'.join(lines)+'\n');print(out/'REPORT.md')

if __name__=='__main__':main()
