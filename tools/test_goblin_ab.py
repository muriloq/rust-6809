#!/usr/bin/env python3
"""Compare two Goblin builds against the same independent XRoar checks."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess
import sys

from build_goblin_disk2_fixture import build_disk2_fixture
from ebdt_disk import read_files
from test_tiny_adventure_wobble_console import run as verify_build


ROOT = Path(__file__).resolve().parents[1]
SECTION = re.compile(r"^\s*[\da-f]+\s+[\da-f]+\s+([\da-f]+)\s+\d+ (\.(?:text|rodata|data|bss|dp))$", re.M)


def digest(data):
    return sha256(data).hexdigest()


def map_sizes(build):
    link_map = (build / "game/program.map").read_text()
    sizes = {name: int(size, 16) for size, name in SECTION.findall(link_map)}
    if not {".text", ".bss", ".dp"} <= sizes.keys():
        raise ValueError(f"Missing linked sections in {build}")
    return sizes


def emulator_run(build, output, emulator, options):
    output.mkdir()
    command = [
        sys.executable, str(ROOT / "tools/test_tiny_adventure_wobble_console_xroar.py"),
        "--build", str(build), "--output", str(output), *options,
    ]
    with (output / "runner.log").open("w") as log:
        result = subprocess.run(command, env={**os.environ, "XROAR": str(emulator)},
                                cwd=ROOT, stdout=log, stderr=subprocess.STDOUT)
    if result.returncode:
        raise RuntimeError(f"XRoar check failed: {output / 'runner.log'}")
    return json.loads((output / "wobble-console-xroar-smoke.json").read_text())


def compare_reports(a, b, checks):
    for key in ("status", "events", "snare_frames_verified", *checks):
        if a.get(key) != b.get(key):
            raise AssertionError(f"A/B mismatch in {key}: {a.get(key)} != {b.get(key)}")
    if a["status"] != "XROAR_PASS" or any(not a.get(key) for key in checks):
        raise AssertionError("Missing XRoar validation")
    # The observer checks actual PCM activity. Compare the number of plays;
    # their reported wall-clock durations are diagnostic.
    if not a["opening_playback_seconds"] or len(a["opening_playback_seconds"]) != len(b["opening_playback_seconds"]):
        raise AssertionError("A/B opening playback count mismatch")


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument("--baseline", type=Path, required=True)
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--raster-xroar", type=Path,
                        default=ROOT / "build/tiny-adventure-raster-trace/build/src/xroar")
    parser.add_argument("--stack-xroar", type=Path, default=ROOT / ".tools/xroar-stack-input/bin/xroar")
    parser.add_argument("--keep-traces", action="store_true", help="keep the multi-gigabyte raw raster captures")
    args = parser.parse_args()

    a, b = [path.resolve() for path in (args.baseline, args.candidate)]
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    assets = ROOT / "examples/goblin/assets"
    disks = [(folder / "goblin.dsk").read_bytes() for folder in (a, b)]
    files_a, files_b = map(read_files, disks)
    if files_a.keys() != files_b.keys():
        raise AssertionError("A/B disk directory mismatch")
    fixed = ["BOOT.SYS", "TITLE.DAT", "WOBBLE.DAT", "SCENES.DAT", "VOICE.BIN"]
    for name in fixed:
        if files_a[name]["data"] != files_b[name]["data"]:
            raise AssertionError(f"A/B mismatch in {name}")
    for folder in (a, b):
        verify_build(folder, assets)

    sections = list(map(map_sizes, (a, b)))
    checks = {
        "raster": (args.raster_xroar.resolve(), ["--full-score"]),
        "restart": (args.stack_xroar.resolve(), ["--resources", "--terminal"]),
        "disk2": (args.stack_xroar.resolve(), ["--resources", "--language", "pt-BR"]),
    }
    reports = {}
    with ThreadPoolExecutor(max_workers=4) as pool:
        jobs = {}
        for label, folder in (("A", a), ("B", b)):
            fixture = output / f"{label}-disk2.dsk"
            fixture.write_bytes(build_disk2_fixture((folder / "goblin.dsk").read_bytes()))
            for case, (emulator, options) in checks.items():
                dest = output / f"{label}-{case}"
                extra = {
                    "raster": ["--raster-trace", str(dest / "fields.bin")],
                    "restart": [],
                    "disk2": ["--disk2-fixture", str(fixture)],
                }
                jobs[label, case] = pool.submit(emulator_run, folder, dest, emulator, [*options, *extra[case]])
        for key, job in jobs.items():
            reports[key] = job.result()
            print(f"{key[0]} {key[1]}: XRoar PASS", flush=True)

    expectations = {
        "raster": ("footer_ram_verified", "digital_raster_verified", "restored_basic"),
        "restart": ("footer_ram_verified", "restored_basic"),
        "disk2": ("disk2_dos_handoff", "disk2_fixture_booted"),
    }
    for case, expected in expectations.items():
        compare_reports(reports["A", case], reports["B", case], expected)
    resources = {
        case: {label: reports[label, case]["resources"] for label in ("A", "B")}
        for case in ("restart", "disk2")
    }
    report = {
        "status": "PASS",
        "disk_sha256": dict(zip(("A", "B"), map(digest, disks))),
        "identical_disk_files": [name for name in files_a if files_a[name]["data"] == files_b[name]["data"]],
        "linked_sections_bytes": dict(zip(("A", "B"), sections)),
        "linked_section_delta_bytes": {name: sections[1].get(name, 0) - sections[0].get(name, 0)
                                       for name in sorted(sections[0].keys() | sections[1].keys())},
        "cases": {
            case: {
                "events": len(reports["B", case]["events"]),
                "snare_frames": reports["B", case]["snare_frames_verified"],
                "opening_plays": len(reports["B", case]["opening_playback_seconds"]),
                "resources": resources.get(case),
            }
            for case in checks
        },
    }
    (output / "summary.json").write_text(json.dumps(report, indent=2) + "\n")
    if not args.keep_traces:
        for label in ("A", "B"):
            (output / f"{label}-raster/fields.bin").unlink()
    print(output / "summary.json")


if __name__ == "__main__":
    main()
