#!/usr/bin/env python3
"""Build pinned NitrOS-9 disks and prepare archived CoCo 3 OS-9 profiles."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import runpy
import zipfile

from setup import ROOT, fetch, run


def main():
    profiles = json.loads((ROOT / "tests/os9_profiles.json").read_text())
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument("--profile", choices=list(profiles), action="append")
    args = parser.parse_args()
    selected = args.profile or [name for name, config in profiles.items() if config["available"]]
    full_lock = json.loads((ROOT / "toolchain.lock.json").read_text())
    lock = full_lock["os9"]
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
               NITROS9DIR=str(ROOT / ".sources/nitros9"), SOURCE_DATE_EPOCH="1796428800")
    media = full_lock["coco3_media"]
    cache = ROOT / ".tools/coco3"
    cache.mkdir(exist_ok=True)
    if any(profiles[name]["machine"] == "coco3" for name in selected):
        pin = media["firmware"]
        archive = fetch(pin["url"], cache / "coco3-mame.zip", pin["sha256"])
        with zipfile.ZipFile(archive) as zipped:
            firmware = zipped.read(pin["member"])
        if len(firmware) != 32768 or hashlib.sha256(firmware).hexdigest() != pin["rom_sha256"]:
            raise RuntimeError("CoCo 3 firmware size/hash mismatch")
        (cache / "coco3-complete.rom").write_bytes(firmware)
    failed = False
    for name in selected:
        config = profiles[name]
        dest = ROOT / "build/os9" / (name if name != "nitros9-l1" else "")
        dest.mkdir(parents=True, exist_ok=True)
        evidence = dict(profile=name, configuration=config, sources=lock)
        if name.startswith("nitros9-l") and config["available"]:
            recipe = ROOT / ".sources/nitros9/recipes" / ("coco3/floppy" if config["machine"] == "coco3" else "coco/floppy")
            run(["make", "-C", recipe, "MINIMAL=1", "CMDS_EXTRA=echo", "KEYRPT=0", "-j4"], env=env)
            image = "l2_coco3_minimal.dsk" if config["machine"] == "coco3" else "l1_coco_minimal.dsk"
            shutil.copyfile(recipe / image, dest / "boot.dsk")
        else:
            pin = media[name]
            archive = fetch(pin["url"], cache / pin["archive"], pin["sha256"])
            with zipfile.ZipFile(archive) as zipped:
                image = zipped.read(pin["member"])
            evidence["archive"] = pin
            if not config["available"]:
                (dest / "upgrade-kit.dsk").write_bytes(image)
                evidence.update(status="UNSUPPORTED", reason=config["reason"])
                (dest / "UNSUPPORTED.json").write_text(json.dumps(evidence, indent=2) + "\n")
                print("UNSUPPORTED", name, config["reason"])
                failed = True
                continue
            (dest / "boot.dsk").write_bytes(image)
            if name == "tandy-l2-beta":
                # The supplied beta is configured for /H0/Cmds although its
                # Init and floppy default descriptor are /DD. Change only
                # the startup path, with a regenerated module CRC.
                utility = ROOT / ".sources/toolshed/build/unix/os9/os9"
                original = dest / "cc3go.original"
                run([utility, "copy", "-r", str(dest / "boot.dsk") + ",cc3go", original])
                data = original.read_bytes()
                if data.count(b"/H0/Cmds") != 1:
                    raise RuntimeError("unexpected pinned beta startup path")
                fixed = data.replace(b"/H0/Cmds", b"/DD/Cmds")
                crc = runpy.run_path(str(ROOT / ".sources/llvm/tools/os9-module-check"))["crc_compute"]
                fixed = fixed[:-3] + ((~crc(fixed[:-3])) & 0xffffff).to_bytes(3, "big")
                assert crc(fixed) == 0x800fe3
                patched = dest / "cc3go.floppy"
                patched.write_bytes(fixed)
                run([utility, "copy", "-r", patched, str(dest / "boot.dsk") + ",cc3go"])
                run([utility, "attr", "-q", "-e", "-pe", "-pr", str(dest / "boot.dsk") + ",cc3go"])
                evidence["startup_configuration"] = dict(old="/H0/Cmds", new="/DD/Cmds",
                    original_sha256=hashlib.sha256(data).hexdigest(), patched_sha256=hashlib.sha256(fixed).hexdigest())
        evidence["boot_sha256"] = hashlib.sha256((dest / "boot.dsk").read_bytes()).hexdigest()
        (dest / "build-info.json").write_text(json.dumps(evidence, indent=2) + "\n")
        print("Prepared", name, dest / "boot.dsk")
    return 2 if failed else 0



if __name__ == "__main__":
    sys.exit(main())
