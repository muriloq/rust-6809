#!/usr/bin/env python3
"""Fetch pinned OS-9 tools and build a minimal CoCo 1/2 NitrOS-9 disk."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys

from setup import ROOT, fetch, run


def main():
    lock = json.loads((ROOT / "toolchain.lock.json").read_text())["os9"]
    for name, pin in lock.items():
        repo = pin.get("repository", "nitros9project/" + name)
        archive = fetch(f"https://codeload.github.com/{repo}/tar.gz/{pin['revision']}", ROOT / ".tools" / (name + ".tar.gz"), pin["sha256"])
        dest = ROOT / ".sources" / name
        marker = dest / ".source-sha256"
        if not marker.exists():
            dest.mkdir(parents=True, exist_ok=True)
            run(["tar", "xf", archive, "--strip-components=1", "-C", dest])
            marker.write_text(pin["sha256"] + "\n")
        elif marker.read_text().strip() != pin["sha256"]:
            raise RuntimeError(f"source pin mismatch: {dest}")
    lw = ROOT / ".sources/lwtools"
    run(["make", "-j4"], cwd=lw)
    run(["make", "-C", ROOT / ".sources/toolshed/build/unix", "NO_COCOFUSE=1", "-j4"])
    tools = [lw / name for name in ["lwasm", "lwlink", "lwar"]] + [ROOT / ".sources/toolshed/build/unix/os9"]
    env = dict(os.environ, PATH=os.pathsep.join(map(str, tools)) + os.pathsep + os.environ["PATH"],
               SOURCE_DATE_EPOCH="1796428800")
    recipe = ROOT / ".sources/nitros9/recipes/coco/floppy"
    run(["make", "-C", recipe, "MINIMAL=1", "CMDS_EXTRA=echo", "KEYRPT=0", "-j4"], env=env)
    dest = ROOT / "build/os9"
    dest.mkdir(exist_ok=True)
    shutil.copyfile(recipe / "l1_coco_minimal.dsk", dest / "boot.dsk")
    pin = dict(sources=lock, boot_sha256=hashlib.sha256((dest / "boot.dsk").read_bytes()).hexdigest())
    (dest / "build-info.json").write_text(json.dumps(pin, indent=2) + "\n")
    print("Built", dest / "boot.dsk")


if __name__ == "__main__":
    main()
