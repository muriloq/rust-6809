#!/usr/bin/env python3
"""Plot audited elapsed OS-9 clock measurements; never label them CPU cycles."""
import argparse
import hashlib
import json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument('input', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    report = json.loads(args.input.read_text())
    assert report['status'] == 'PASS'
    assert report['csv_sha256'] == hashlib.sha256(args.input.with_suffix('.csv').read_bytes()).hexdigest()
    plt.rcParams['svg.hashsalt'] = 'rust-6809-parser'
    fig, axes = plt.subplots(1, 2, figsize=(13, 10), sharey=True)
    for ax, profile in zip(axes, ['nitros9-l2', 'tandy-l2']):
        for offset, opt, color in [(-.19, '0', '#2c5b9e'), (.19, '2', '#00816e')]:
            rows = sorted([r for r in report['rows'] if r['profile'] == profile and r['opt'] == opt], key=lambda r: r['vector'])
            times = [r['median_guest_seconds'] for r in rows]
            ax.barh([r['vector'] + offset for r in rows], times, height=.36, color=color, label='O' + opt)
        ax.set_title(profile)
        ax.set_xlabel('Elapsed OS-9 guest-clock seconds per conversion')
        ax.set_axisbelow(True)
        ax.grid(axis='x', alpha=.2)
        ax.legend()
    labels = []
    for row in rows:
        text = row['decimal']
        if len(text) > 30:
            text = text[:24] + '… (%d chars)' % len(text)
        labels.append('%02d  %s' % (row['vector'], text))
    axes[0].set_yticks(range(len(labels)), labels)
    axes[0].invert_yaxis()
    fig.suptitle('Rust f64 decimal conversion on OS-9', fontsize=18)
    fig.text(.02, .015, 'Three repetitions; medians. One-second clock resolution (about ±1 s per interval).\n'
             'Instrumented copy of the explicit IEEE boundary corpus. Zero bars indicate less than clock resolution.\n'
             'Elapsed guest time includes interrupts/scheduling; this is not a CPU-cycle benchmark. Physical hardware not measured.', fontsize=9)
    fig.tight_layout(rect=(0, .08, 1, .96))
    args.output.mkdir(parents=True, exist_ok=True)
    for extension in ['svg', 'png', 'pdf']:
        metadata = {'Date': None} if extension == 'svg' else {'CreationDate': None, 'ModDate': None} if extension == 'pdf' else {}
        fig.savefig(args.output / ('parser-os9.' + extension), dpi=160, metadata=metadata)
        if extension == 'svg':
            path=args.output / 'parser-os9.svg'
            path.write_text('\n'.join(line.rstrip() for line in path.read_text().splitlines())+'\n')
    metadata = dict(input_sha256=hashlib.sha256(args.input.read_bytes()).hexdigest(),
                    generator_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                    matplotlib=matplotlib.__version__,
                    files={name: hashlib.sha256((args.output / name).read_bytes()).hexdigest()
                           for name in ['parser-os9.svg', 'parser-os9.png', 'parser-os9.pdf']})
    (args.output / 'parser-manifest.json').write_text(json.dumps(metadata, indent=2) + '\n')
    print(args.output / 'parser-os9.svg')


if __name__ == '__main__':
    main()
