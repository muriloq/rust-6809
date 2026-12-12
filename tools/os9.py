"""OS-9 disk execution using the existing XRoar and upstream disk utilities."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess

from coco import RunnerError

ROOT = Path(__file__).resolve().parents[1]


def validate_files(output, status, done, vector):
    if done != b"DONE \r":
        raise TimeoutError("OS-9 startup did not finish")
    if len(status) != 6 or status[:4] != b"EXIT":
        raise RunnerError("missing/malformed supervisor exit-status packet")
    code = int.from_bytes(status[4:], "big")
    result = dict(child_exit=code, output_hex=output.hex(), completed=True)
    if code >= 256:
        raise RunnerError(f"OS-9 fork/wait failed: ${code:04x}")
    if code:
        result.update(status="PANIC_OR_TRAP", panic_handler_reached=code == 101 and output == b"PNIC")
    elif len(output) != 4:
        raise RunnerError(f"OS-9 result length {len(output)}, expected 4")
    else:
        actual = int.from_bytes(output, "big")
        result.update(actual=actual, status="PASS" if actual == vector["expected"] else "WRONG_RESULT")
    result["verified"] = result["status"] == vector.get("expected_status", "PASS") and (
        result["status"] != "PANIC_OR_TRAP" or result.get("panic_handler_reached", False))
    return result


def validate_locations(packet):
    if len(packet) != 14 or packet[:7] != packet[7:]:
        raise RunnerError("OS-9 process/DP/stack/code snapshot changed across Rust call")
    data = int.from_bytes(packet[:2], "big")
    if not data or data & 255 or packet[2] != data >> 8:
        raise RunnerError("OS-9 process data base and direct page disagree")
    return dict(data_base=data, direct_page=packet[2], stack=int.from_bytes(packet[3:5], "big"),
                code_entry=int.from_bytes(packet[5:7], "big"))


def execute_os9(folder, vectors, relocate=False):
    boot = Path(os.environ.get("OS9_BOOT_DSK", ROOT / "build/os9/boot.dsk"))
    utility = Path(os.environ.get("OS9_TOOL", ROOT / ".sources/toolshed/build/unix/os9/os9"))
    binary = Path(os.environ.get("XROAR", "~/xroar/bin/xroar")).expanduser()
    roms = Path(os.environ.get("COCO_ROMS", "/home/muriloq/ebdt/web-emulators/coco"))
    for path in [boot, utility, binary, *(roms / name for name in ["bas13.rom", "extbas11.rom", "disk11.rom"])]:
        if not path.is_file():
            raise RunnerError(f"missing OS-9 prerequisite: {path}; run tools/setup_os9.py")
    (folder / "os9-runtime.json").write_text(json.dumps(dict(boot=str(boot),
        boot_sha256=hashlib.sha256(boot.read_bytes()).hexdigest(), xroar=str(binary), utility=str(utility),
        simulated_seconds=120, wall_seconds=30, relocation_probe=relocate), indent=2) + "\n")
    results = []
    jobs = [(vector, False) for vector in vectors]
    if relocate:
        jobs += [(vector, True) for vector in vectors]
    for sequence, (vector, padded) in enumerate(jobs, 1):
        work = folder / f"vector-{sequence:03}"
        work.mkdir()
        record = dict(input=vector["input"], expected=vector["expected"], layout="padded" if padded else "normal")
        try:
            disk = work / "test.dsk"
            shutil.copyfile(boot, disk)
            (work / "input").write_bytes(b"".join(n.to_bytes(2, "big") for n in vector["input"]))
            (work / "startup").write_bytes(b'runner </dd/input >/dd/output\recho DONE >/dd/done\r')

            def tool(*args, required=True):
                run = subprocess.run([str(utility), *map(str, args)], capture_output=True, timeout=10)
                with (work / "disk.log").open("ab") as log:
                    log.write(repr(args).encode() + b"\n" + run.stdout + run.stderr)
                if required and run.returncode:
                    raise RunnerError(f"os9 {args[0]} exited {run.returncode}; see {work / 'disk.log'}")
                return run.returncode

            for source, dest in [(folder / "test.os9", "CMDS/regression"),
                                 (folder / ("runner-padded.os9" if padded else "runner.os9"), "CMDS/runner"),
                                 (work / "input", "input"), (work / "startup", "startup")]:
                tool("copy", "-r", source, str(disk) + "," + dest)
            if padded:
                tool("copy", "-r", folder / "padding.os9", str(disk) + ",CMDS/padding")
                tool("attr", "-q", "-e", "-pe", "-pr", str(disk) + ",CMDS/padding")
            for name in ["regression", "runner"]:
                tool("attr", "-q", "-e", "-pe", "-pr", str(disk) + ",CMDS/" + name)
            args = [str(binary), "-c", "/dev/null", "-machine", "cocous", "-machine-cpu", "6809", "-ram", "64",
                    "-bas", str(roms / "bas13.rom"), "-extbas", str(roms / "extbas11.rom"),
                    "-cart", "rsdos", "-cart-rom", str(roms / "disk11.rom"), "-ui", "null", "-ao", "null",
                    "-no-ratelimit", "-load-fd0", str(disk.resolve()), "-type", "DOS\r", "-timeout", "120"]
            with (work / "xroar.log").open("w") as log:
                log.write(repr(args) + "\n"); log.flush()
                run = subprocess.run(args, stdout=log, stderr=subprocess.STDOUT, timeout=30)
            if run.returncode:
                raise RunnerError(f"XRoar exited {run.returncode}")
            files = {}
            for name in ["output", "status", "done", "locations"]:
                if tool("copy", str(disk) + "," + name, work / name, required=False) == 0:
                    files[name] = (work / name).read_bytes()
                else:
                    files[name] = b""
            record.update(validate_files(files["output"], files["status"], files["done"], vector))
            if record["child_exit"] == 0:
                record["locations"] = validate_locations(files["locations"])
                if padded:
                    original = results[sequence - len(vectors) - 1].get("locations", {})
                    if any(record["locations"][key] == original.get(key) for key in ["data_base", "code_entry"]):
                        raise RunnerError("relocation probe did not move both child code and process data")
        except (TimeoutError, subprocess.TimeoutExpired) as error:
            record.update(status="TIMEOUT", detail=str(error), verified=False)
        except (RunnerError, OSError) as error:
            record.update(status="RUNNER_ERROR", detail=str(error), verified=False)
        (work / "result.json").write_text(json.dumps(record, indent=2) + "\n")
        results.append(record)
    return results
