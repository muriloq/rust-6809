#!/usr/bin/env python3
"""Compare enemy caps using the complete game loop on the same long wave."""

import argparse
import json
import os
from pathlib import Path
from orbital_artifact import disk_path
import statistics

from bench_measure import MASTER_HZ, TICKS_PER_CYCLE, delta_cycles, ticks
from coco import CoCo
from smoke import symbols
from std_disk_gate import prepare, release
from test_orbital_patrol import REFILL, WAVE, Session, key

ROOT = Path(__file__).resolve().parents[1]
CPU_HZ = MASTER_HZ / TICKS_PER_CYCLE


def benchmark(build, output, caps, frames):
    mode = json.loads((build/'manifest.json').read_text())['mode']
    image = prepare(disk_path(build).read_bytes())
    labels = symbols(build/'game/program.map')
    for cap in caps:
        disk = output/f'cap{cap}.dsk'
        disk.write_bytes(image)
        with CoCo(disk,output/f'cap{cap}.log','decb',pseudo_regs=True) as machine:
            remote = machine.remote
            remote.sock.settimeout(20)
            release(remote)
            remote.until(labels['_start'])
            game = Session(remote,labels,32 if mode.startswith('sg24') else 16)
            game.presented()
            game.pulse(32)
            refill = game.wait(REFILL)
            # Let the real refill transition launch Wave 11 and its full roster.
            # Change only the tested cap and selected wave.
            remote.write(int.from_bytes(refill[39:41],'big'),b'\x09')
            remote.write(int.from_bytes(refill[41:43],'big'),bytes([cap]))
            frame = game.wait(WAVE)
            assert frame[2] == 10 and frame[24] == 1
            key(remote, 32)
            elapsed, population = [], []
            directions = (97, 100)
            for update in range(frames):
                if update % 18 == 0:
                    direction = update//18 % 2
                    key(remote,directions[direction-1],0)
                    key(remote,directions[direction])
                then = ticks(remote)
                frame = game.step()
                assert frame[0] == WAVE
                elapsed.append(delta_cycles(then,ticks(remote)))
                population.append(frame[24])
            saturated = [cycles for cycles, active in zip(elapsed,population) if active == cap]
            p95 = sorted(saturated)[(len(saturated)*95-1)//100] if saturated else None
            yield dict(mode=mode,cap=cap,sampled_frames=frames,peak_enemies=max(population),saturated_frames=len(saturated),
                       mean_fps=round(CPU_HZ/statistics.mean(elapsed),2),
                       saturated_fps=round(CPU_HZ/statistics.mean(saturated),2) if saturated else None,
                       saturated_p95_ms=round(1000*p95/CPU_HZ,2) if p95 else None,max_ms=round(1000*max(elapsed)/CPU_HZ,2))


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument('--build',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--caps',nargs='+',type=int,default=[2,3,4,5],choices=range(2,6))
    parser.add_argument('--frames',type=int,default=145)
    args = parser.parse_args()
    args.output.mkdir(parents=True,exist_ok=False)
    os.environ['XROAR'] = str(ROOT/'.tools/xroar-input/bin/xroar')
    records = []
    for row in benchmark(args.build,args.output,args.caps,args.frames):
        records.append(row)
        print(row,flush=True)
    (args.output/'summary.json').write_text(json.dumps(records,indent=2)+'\n')


if __name__ == '__main__':
    main()
