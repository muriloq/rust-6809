#!/usr/bin/env python3
"""Render the measured Brickstorm benchmark artifacts as Markdown and JSON."""
import collections
import csv
import datetime
import hashlib
import json
from pathlib import Path
import statistics
import subprocess

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'build/brickstorm-benchmark'
HZ=14318180/16
BUDGET=HZ/30


def stats(values):
    return dict(samples=len(values),median=statistics.median(values),worst=max(values),effective_hz_median=HZ/statistics.median(values),effective_hz_worst=HZ/max(values),over_budget=sum(v>BUDGET for v in values))


def table(headers,rows):
    def cell(value):return str(value).replace('&','&amp;').replace('<','&lt;').replace('>','&gt;').replace('|','\\|')
    return '\n'.join(['| '+' | '.join(headers)+' |','| '+' | '.join(['---']*len(headers))+' |',*['| '+' | '.join(cell(v) for v in row)+' |' for row in rows]])


def read_tsv(path):
    return list(csv.DictReader(path.open(),delimiter='\t'))


def main():
    p=OUT
    release=json.loads((p/'release/emulator-verification.json').read_text())
    bench=json.loads((p/'instrumented/benchmark.json').read_text())
    traced=json.loads((p/'instrumented-trace/benchmark.json').read_text())
    analysis=json.loads((p/'analysis.json').read_text())
    assert release['integration']=='PASS' and not release['trace_replay']
    assert len(bench['cases'])==7 and all(len(c['samples'])==10 for c in bench['cases'])
    replay_sync_differences=[]
    for c in bench['cases']:
        assert all(s['total']==sum(s[k] for k in ['simulation','audio','render','sync_and_loop']) for s in c['samples'])
        other=next(x for x in traced['cases'] if x['name']==c['name'])
        for s,t in zip(c['samples'],other['samples']):
            assert all(s[k]==t[k] for k in s if k not in ('sync_and_loop','total')),'active work or telemetry replay diverged'
            if s['total']!=t['total']:replay_sync_differences.append({'fixture':c['name'],'frame':s['frame'],'timing_total':s['total'],'trace_total':t['total']})
    assert (p/'release/brstorm.dsk').read_bytes()==(ROOT/'build/brickstorm/brstorm.dsk').read_bytes()
    ready=[s for s in release['stages'] if s['sample_kind']=='ready_stationary']
    play=[s for s in release['stages'] if s['sample_kind']=='gameplay']
    assert [s['total_cycles'] for s in play]==release['play_samples']
    groups={'release_ready':stats([s['total_cycles'] for s in ready]),'release_gameplay':stats(release['play_samples'])}
    for c in bench['cases']:groups[c['name']]=stats([s['total']for s in c['samples'][2:]])
    hashes={}
    inputs=[p/'release/brstorm.dsk',p/'release/target/test.bin',p/'release/intro.bin',p/'release/target/program.map',p/'release/intro.map',p/'instrumented-target/test.bin',p/'instrumented-target/test.dsk',p/'instrumented-target/program.map',ROOT/'.tools/xroar-input/bin/xroar',ROOT/'.sources/mc6809/bin/mc6809-decb-clang',ROOT/'.tools/bootstrap/bin/rustc']
    inputs+=list((ROOT/'examples/brickstorm/src').glob('*'))+[ROOT/'examples/brickstorm/Cargo.toml',ROOT/'examples/brickstorm/build.rs']
    inputs += [ROOT/'tools'/name for name in ['test_brickstorm.py','benchmark_brickstorm.py','analyze_brickstorm_benchmark.py','report_brickstorm_benchmark.py','ghidra/BrickstormAnalysis.java','coco.py','bench_measure.py','std_disk_gate.py','ebdt_disk.py','smoke.py']]
    for path in inputs:
        if path.is_file():hashes[str(path.relative_to(ROOT))]=hashlib.sha256(path.read_bytes()).hexdigest()
    versions={}
    for name,cmd in [('xroar',[str(ROOT/'.tools/xroar-input/bin/xroar'),'-version']),('rustc',[str(ROOT/'.tools/bootstrap/bin/rustc'),'--version']),('clang',[str(ROOT/'.sources/mc6809/bin/mc6809-decb-clang'),'--version']),('java',['/usr/lib/jvm/java-25-openjdk-amd64/bin/java','-version'])]:
        run=subprocess.run(cmd,capture_output=True,text=True,check=True);versions[name]=(run.stdout+run.stderr).strip()
    evidence=dict(created_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),git_head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),working_tree='existing uncommitted changes; benchmark uses packaged release and separate current-source instrumented build',hashes=hashes,versions=versions,cpu_hz=HZ,budget_30hz=BUDGET,statistics=groups,replay_sync_differences=replay_sync_differences)
    (p/'results.json').write_text(json.dumps(evidence,indent=2)+'\n')
    lines=['# Brickstorm: XRoar and Ghidra benchmark','',f"Measured {evidence['created_utc']}. NTSC CoCo 1/2, 64 KiB, original MC6809, fixed SAM slow mode; {HZ:,.2f} CPU cycles/s. The 30 Hz budget is **{BUDGET:,.2f} cycles/update**.",'',
    f"The packaged release passes correctness checks but misses 30 Hz during gameplay. The slowest of eight steady gameplay samples costs **{groups['release_gameplay']['worst']:,} cycles**, or **{groups['release_gameplay']['effective_hz_worst']:.2f} updates/s**. The median is **{groups['release_gameplay']['median']:,.1f} cycles**. All eight exceed the budget. These are sampled results, not an exhaustive worst-case bound. Dense instrumented fixtures are substantially slower.",'',
    '## Provenance and method','',
    f"Release disk SHA-256: `{analysis['disk_sha256']}`. `PROGRAM.DAT` equals the decoded linked gameplay payload followed by zero sector padding. The packaged `INTRO.BIN` also matches the saved opening module. The release disk and game sources were preserved. Existing uncommitted source changes were present before this task.",'',
    'Release gameplay is decoded at `$4D00`, entry `$4E00`. Opening records load independently at `$2800` (4,791 bytes) and `$4400` (1,457 bytes); the intervening hole is retained only in the analysis image. The opening is a separate Ghidra program, so overlapping layouts are never merged. Exact binary, image, map, compiler, emulator, and source hashes are in `results.json` and `analysis.json`.', '',
    'Timing reuses `tools/test_brickstorm.py` against a copied packaged disk. Its test-only BASIC handshake/wrapper preserves the game payload. XRoar runs headless with audio output disabled and rate limiting disabled; emulated DAC writes and sound execution remain active. Exact emulator arguments are the first line of every replay log. Fixed SAM slow mode is asserted; a stepped release `LDX #$4C8F` calibrates 3 CPU cycles, and the instrumented `RTS` calibrates 5. Each CPU cycle is 16 master-event ticks. Debugger stops do not advance emulated time.','',
    'A separate current-source executable uses `benchmark` plus the default `direct-sprites` feature, release size optimization, fat LTO, one codegen unit, and `--no-panic-locations`. The ordinary instrumented build overflowed the `$FE00` application-RAM limit; omitting panic source locations allowed it to fit. `build.log`, `instrumented-target/cargo.log`, and `instrumented-target/link.log` retain the successful build. These timings include instrumentation and fixture overhead between frame boundaries and are not a byte-identical release comparison. Fixture setup occurs before frame 1.','',
    'All seven fixtures retain ten consecutive frames. Steady summaries use human-numbered frames 3–10 (JSON indices 2–9). Separate replays trace eight release gameplay frames, eight opening fields, and fixture frame 4 in each of seven cases. Timing tables use the untraced runs only. Active-stage timings and telemetry match their separate fixture trace replays; three gate-opening samples differ only in synchronization/loop time (209 cycles in two steady frames, 1,881 in the cold first frame). These phase differences are retained in `results.json`, and trace timings are excluded from results.','',
    '## Release measurements','',
    table(['Interval','Samples','Median cycles','Worst cycles','Median / worst effective Hz','Over 30 Hz budget'],[[name,s['samples'],f"{s['median']:,.1f}",f"{s['worst']:,}",f"{s['effective_hz_median']:.2f} / {s['effective_hz_worst']:.2f}",f"{s['over_budget']}/{s['samples']}"] for name,s in groups.items() if name.startswith('release_')]),'',
    f"Ready statistics use eight consecutive stationary frames, separate from the input/movement checks retained in raw JSON. The earlier stationary ready sample is **{release['ready_frame_cycles']:,} cycles** (the approved baseline was 29,770), but consecutive stationary frames alternate **29,979 / 29,771**; four of eight slightly exceed the strict 30 Hz budget. NTSC two-field cadence is about 29.96 Hz. The approved gameplay baseline was 44,906 cycles. Moving the paddle during ready is much more expensive and is excluded from stationary summaries.",'',
    'Opening-field intervals alternate **15,105 and 14,763 cycles**, averaging **14,934 cycles/field**, about **59.92 fields/s**. Eight successive field markers preserve the expected alternating delay phases. These are opening-kernel field intervals, separate from gameplay updates.','',
    f"The one-time serve frame costs **{release['round_start_cycles']:,} cycles** ({release['round_start_cycles']/HZ:.3f} s), including the five-note phrase, rendering, and synchronization. The phrase crosses {release['round_start_fields']} fields; per-note measured frequency/duration and triangle-DAC checks are retained in `release/emulator-verification.json`. Held fire does not repeat it. It is excluded from steady gameplay statistics.",'',
    table(['Gameplay stage','Median cycles','Worst stage cycles'],[[key,f"{statistics.median(s[key] for s in play):,.1f}",f"{max(s[key] for s in play):,}"] for key in ['simulation_cycles','render_audio_cycles','sync_cycles','total_cycles']]),'',
    'The stage medians need not sum to the total median, because they can occur in different frames. Simulation includes input scanning and the simulation marker boundary. Rendering plus audio includes sound selection, DAC guard work, rendering, and its marker; the release has no independent audio-done marker. Synchronization includes waiting, page swapping, loop work, and the next frame marker. Only these XRoar intervals receive cycle attribution.','',
    f"On the slowest sampled gameplay frame, simulation = {max(play,key=lambda s:s['total_cycles'])['simulation_cycles']:,}, render plus audio = {max(play,key=lambda s:s['total_cycles'])['render_audio_cycles']:,}, and synchronization = {max(play,key=lambda s:s['total_cycles'])['sync_cycles']:,} cycles. Active work alone exceeds the budget: median simulation plus render/audio is {statistics.median(s['simulation_cycles']+s['render_audio_cycles'] for s in play):,.1f} cycles. Removing the wait alone cannot meet 30 Hz.",'',
    '## Instrumented fixtures','',
    table(['Fixture (frames 3–10)','Median / worst cycles','Median / worst Hz','Over budget'],[[c['name'],f"{groups[c['name']]['median']:,.1f} / {groups[c['name']]['worst']:,}",f"{groups[c['name']]['effective_hz_median']:.2f} / {groups[c['name']]['effective_hz_worst']:.2f}",f"{groups[c['name']]['over_budget']}/8"] for c in bench['cases']]),'',
    table(['Fixture','Simulation median / max','Audio median / max','Render median / max','Sync+loop median / max'],[[c['name']]+[f"{c['summary'][k]['median']:,.1f} / {c['summary'][k]['max']:,}" for k in ['simulation','audio','render','sync_and_loop']]for c in bench['cases']]),'',
    '**Fixture qualification:** brick and paddle audio contacts occur in the retained cold frames; their frames 3–10 summaries are post-contact evolution, not sustained contact workloads. Both stress fixtures start with three balls and four drops, but frame 10 has three drops after a pickup/removal. The failed retention checks and the passing resize checks are preserved in raw JSON. Width grows 48→80; frame 10 is included as required. Do not interpret these samples as ten frames with four active drops. The forced-audio fixture plays the newest selected note rather than mixing eight pitches. All seven runs return successfully to BASIC.','',
    '## Ghidra correlation and sampled stack','',
    'Ghidra **12.2 PUBLIC**, Java **25**, language **`6809:BE:16:default`**, imports raw images with DECB envelopes removed. Matching map symbols seed entry points; traced PCs seed additional disassembly. `ghidra/*/listing.tsv`, `functions.tsv`, `trace-ownership.tsv`, and `hotspots.tsv` retain listings, Ghidra body sizes, per-PC ownership, and dynamic instruction counts. Map extents and Ghidra function bodies are distinct: local assembly labels can split a routine, and disassembly can omit compiler-generated blocks. Instruction counts are not CPU cycles. Ghidra warnings about unavailable direct-page memory and some constructor/decompiler paths are retained in `headless.log`; no decompiler output is treated as behavioral proof.','']
    hotspot_rows=[];ownership=[]
    for name,m in analysis['modules'].items():
        folder=p/'ghidra'/name; funcs={r['entry']:r for r in read_tsv(folder/'functions.tsv')}; counts=read_tsv(folder/'hotspots.tsv')
        for row in counts[:10]:
            fn=funcs.get(row['address']);hotspot_rows.append([name,'$'+row['address'],row['symbol'],row['map_extent_bytes'],fn['body_bytes'] if fn else 'local label / no entry',row['instructions']])
        pcs=read_tsv(folder/'trace-ownership.tsv'); missing=[r for r in pcs if r['function']=='UNMATCHED'];undecoded=[r for r in pcs if r['disassembled']=='false']
        ownership.append([name,m['trace_instructions'],len(missing),sum(int(r['instructions'])for r in missing),len(undecoded),f"${m['minimum_sampled_sp']:04X}" if m['minimum_sampled_sp'] else 'unsampled'])
    lines += [table(['Module','Dynamic instructions','Unowned PCs','Unowned instructions','Undecoded PCs','Minimum sampled SP'],ownership),'',table(['Module','Entry','Map symbol / label','Map extent bytes','Ghidra body bytes','Dynamic instructions'],hotspot_rows),'',
    'The release trace has **68,899 instructions**. Its only unowned PC is `$010C`, the runtime-installed IRQ jump vector, executed 24 times. It lies outside the imported gameplay image. The instrumented vector executes 52 times. Additional instrumented PCs have a map owner but no Ghidra function body owner; the full list is in `ghidra/instrumented/trace-ownership.tsv`. They are disassembled but must not be assigned silently to a neighboring Ghidra function. Opening trace ownership is reported independently.','',
    'Sampled release stack descends from frame-entry `$42EA` to `$4112`, **at least 472 bytes** below frame entry. The instrumented sampled minimum is `$40E0`; individual fixture depths relative to their own frame-entry SP are in `instrumented-trace/benchmark.json`. Opening sampled minimum is `$4324`. These are lower bounds from the specified trace windows, not maximum program stack requirements; initialization, serve audio, and other untraced paths can use more.','',
    'No traced in-image instruction byte differs from its imported binary in these windows, and no traced PC executes multiple byte encodings. The IRQ vector at `$010C` is runtime-patched code outside the image. Other unexecuted self-modifying paths are not excluded by this check.','',
    '## Best optimization candidates','',
    '1. **Expanded/moving paddle rendering and dirty restoration.** The instrumented trace spends 47,112 instructions in the 981-byte procedural paddle path, 30,959 in restoration, and 12,426 in `dot`. The only compiled paddle case is width 48 with its left edge aligned to 8 pixels. Expanded widths and alternate alignment fall back to the procedural path; its procedural fallback and the dense-object repaint policy make moving/resizing workloads expensive. Prioritize coverage of actual widths/alignments and reduce redundant old/new dirty-span restoration. Verify both SG24 page histories, overlap/color-pair behavior, and compare linked bytes before adding tables.','',
    '2. **Simulation arithmetic and copies.** The release trace records 15,456 instructions in `Game::step`, 4,568 in signed 32-bit division, and 3,720 in `memcpy`. Ghidra shows the division’s multi-byte shift/rotate loop and byte-at-a-time copy loop. Source uses variable-step paddle interpolation and 32-bit fixed-point contact math. Prove operand bounds before narrowing operations or replacing divisions with lookup/step plans; inspect inlined array/state copies. Preserve collision, multiball, and rounding behavior. No per-function cycle estimate is inferred from these counts.','',
    '3. **Rendering control overhead and repeated tests.** `draw_with_assets` alone is 18,588 release-trace instructions; restoration adds 2,634 and rectangle intersection adds 2,528. Coalesce dirty spans and avoid repeated bookkeeping where measured object movement permits it. The immutable ready pose already approaches 30 Hz, so input scanning and page-swap overhead also deserve measurement after the larger costs are reduced.','',
    '4. **Audio and synchronization.** Forced collision audio contributes 12,424 measured audio-stage cycles per steady stress frame, including DAC setup/teardown; this cost compounds heavy rendering. Ghidra identifies the bounded delay loop. Serve audio is intentional one-time latency. In release `coco_main`, the field-counter polling loop at `$C091..$C0BD` executes 137 times over eight traced frames, repeatedly entering a critical section to read `$576F`. The page-swap call follows at `$C0D3`. `Clock::wait` targets the previous count + 2 if less than two fields elapsed; after an overrun it targets the current count + 1. Active work exceeding two fields therefore pushes free flight toward three-field updates. Synchronization/page swap remains a measured several-thousand-cycle stage; skipping its wait alone cannot meet the budget.','',
    'These are candidates for a separate optimization change. This benchmark does not modify the game or promise gains. Prioritize linked code bytes, with cycle and stack/RAM effects measured alongside them.','',
    '## Validation and artifact index','',
    'Release replay: PASS for invisible-page writes, no simulation framebuffer writes, bottom four scanlines stable in both pages, alternating opening fields, source-image handoff, sprite oracle, controls, one ball on first serve, one-time phrase, IRQ/PIA restoration, and return to BASIC. Release 30 Hz performance: FAIL. Instrumented sampling: seven of seven fixtures completed; two stress fixture retention qualifications remain as described above.','',
    '- `results.json`: derived statistics, hashes, tool versions, source fingerprint.\n- `release/emulator-verification.json`: all labeled raw release stage timings and correctness results.\n- `instrumented/benchmark.json`: all 70 raw fixture frames and steady summaries.\n- `release-trace/`, `opening-trace/`, `instrumented-trace/`: separate replay logs and trace reports.\n- `analysis.json`, `ghidra/*/trace-summary.json`: module hashes, raw layouts, byte comparisons, per-log trace counts, commands.\n- `ghidra/*/`: raw images, symbol/PC inputs, listings, functions, hotspot tables, saved projects, headless logs.\n- `commands.sh`: reproduction commands; XRoar debugger requires loopback socket access.','',
    'Tool versions: `'+versions['rustc']+'`; `'+versions['clang'].splitlines()[0]+'`; `'+versions['xroar'].splitlines()[0]+'`. Full version strings are retained in JSON.']
    (p/'REPORT.md').write_text('\n'.join(lines)+'\n')
    (p/'hotspots.tsv').write_text('module\tentry\tsymbol\tmap_extent_bytes\tghidra_body_bytes\tdynamic_instructions\n'+'\n'.join('\t'.join(str(v)for v in row)for row in hotspot_rows)+'\n')
    print(p/'REPORT.md')

if __name__=='__main__':main()
