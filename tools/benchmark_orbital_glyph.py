#!/usr/bin/env python3
"""Pair matching Orbital builds before/after renderer changes with full-game replays."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import statistics

from benchmark_orbital_blitters import execute

ROOT = Path(__file__).resolve().parents[1]


def subgroup(before, after, predicate):
    indices = [i for i, sample in enumerate(before['samples']) if predicate(sample)]
    if not indices:
        return dict(frames=0)
    means = [{key: statistics.mean(result['samples'][i][key] for i in indices)
              for key in ('simulation_audio', 'render', 'sync_copy', 'total')}
             for result in (before, after)]
    return dict(frames=len(indices), before_mean_cycles=means[0], after_mean_cycles=means[1],
                cycle_reduction_percent={key: 100 * (1 - means[1][key] / means[0][key]) for key in means[0]})


def main():
    p = argparse.ArgumentParser(__doc__)
    p.add_argument('--build-root', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--frames', type=int, default=580)
    p.add_argument('--caps', nargs='+', type=int, choices=range(2, 6), default=[2, 5])
    args = p.parse_args()
    if args.frames < 1:
        p.error('--frames must be positive')
    args.output.mkdir(parents=True, exist_ok=False)
    os.environ['XROAR'] = str(ROOT / '.tools/xroar-input/bin/xroar')
    report = dict(status='RUNNING', workload='Starts in Wave 11 and permits refill and following waves, stops at first terminal screen or frame budget; frame-indexed held fire and alternating Z/X; every presented framebuffer byte and normalized marker compared',
                  configuration='release opt-level=s, fat LTO; specialized blitter, triangle music, blitter-ab, no opening, no panic locations',
                  source_sha256={str(f.relative_to(ROOT)): hashlib.sha256(f.read_bytes()).hexdigest()
                                 for f in (ROOT / 'examples/orbital-patrol/src/lettering.S',
                                           ROOT / 'examples/orbital-patrol/src/lettering.rs',
                                           ROOT / 'examples/orbital-patrol/src/decimal.rs',
                                           ROOT / 'examples/orbital-patrol/src/coco.rs',
                                           ROOT / 'examples/orbital-patrol/src/game.rs',
                                           ROOT / 'examples/orbital-patrol/src/hud.rs',
                                           ROOT / 'examples/orbital-patrol/src/regions.rs',
                                           ROOT / 'examples/orbital-patrol/src/blit.rs',
                                           ROOT / 'tools/pack_orbital_hud.py',
                                           ROOT / 'tools/benchmark_orbital_blitters.py')}, pairs=[])
    for mode in ('pmode3', 'pmode4'):
        before, after = (args.build_root / f'{version}-{mode}' for version in ('before', 'after'))
        manifests = [json.loads((folder / 'manifest.json').read_text()) for folder in (before, after)]
        for field in set(manifests[0]) | set(manifests[1]):
            if field not in ('disk_sha256', 'game_bytes'):
                assert manifests[0][field] == manifests[1][field], field
        assert manifests[0]['mode'] == mode and manifests[0]['blitter_ab']
        for cap in args.caps:
            results = []
            golden = None
            for version, folder in (('before', before), ('after', after)):
                out = args.output / f'{version}-{mode}-cap{cap}'
                out.mkdir()
                result, golden = execute(folder, out, cap, args.frames, golden, allow_transitions=True)
                results.append(result)
            pair = dict(mode=mode, cap=cap, before=results[0], after=results[1],
                        cycle_reduction_percent={key: 100 * (1 - results[1]['summary'][key]['mean'] / results[0]['summary'][key]['mean'])
                                                 for key in ('simulation_audio', 'render', 'sync_copy', 'total')})
            pair['subgroups'] = {name: subgroup(*results, predicate) for name, predicate in (
                ('wave', lambda s: s['state'] == 1),
                ('refill', lambda s: s['state'] == 2),
                ('audio_active', lambda s: s['audio_flags'] != 0),
                ('saturated', lambda s: s['state'] == 1 and s['enemies'] == cap))}
            report['pairs'].append(pair)
            (args.output / 'summary.json').write_text(json.dumps(report, indent=2) + '\n')
            print(mode, 'cap', cap, pair['cycle_reduction_percent'], flush=True)
    report['status'] = 'PASS'
    (args.output / 'summary.json').write_text(json.dumps(report, indent=2) + '\n')


if __name__ == '__main__':
    main()
