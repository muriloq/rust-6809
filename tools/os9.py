"""OS-9 disk execution using the existing XRoar and upstream disk utilities."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess

from coco import RunnerError

ROOT = Path(__file__).resolve().parents[1]
PROFILES = json.loads((ROOT / "tests/os9_profiles.json").read_text())


def execution_limits(profile, vector):
    """Simulated CPU time is separate from the bounded host watchdog."""
    coco3 = PROFILES[profile]["machine"] == "coco3"
    seconds = vector.get("simulated_seconds", 240 if coco3 else 120)
    if type(seconds) is not int or seconds <= 0:
        raise RunnerError("OS-9 simulated_seconds must be a positive integer")
    return dict(simulated_seconds=seconds, wall_seconds=60 if coco3 else 30)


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


def validate_locations(packet, level=1):
    width = 15 if level >= 2 else 7
    if len(packet) != width * 2 or packet[:width] != packet[width:]:
        raise RunnerError("OS-9 process/DP/stack/code snapshot changed across Rust call")
    data = int.from_bytes(packet[:2], "big")
    if (not data and level == 1) or data & 255 or packet[2] != data >> 8:
        raise RunnerError("OS-9 process data base and direct page disagree")
    result = dict(data_base=data, direct_page=packet[2], stack=int.from_bytes(packet[3:5], "big"),
                  code_entry=int.from_bytes(packet[5:7], "big"))
    if level >= 2:
        mmu = list(packet[7:15])
        if any(bank > 63 for bank in mmu):
            raise RunnerError("invalid CoCo 3 MMU snapshot")
        result.update(mmu=mmu, physical_data=mmu[data >> 13] * 8192 + (data & 8191),
                      physical_code=mmu[result["code_entry"] >> 13] * 8192 + (result["code_entry"] & 8191))
    return result


def execute_os9(folder, vectors, relocate=False, profile="nitros9-l1", executor=None, validator=None, additional_modules=(), observer=None):
    config = PROFILES[profile]
    boot = Path(os.environ.get("OS9_BOOT_DSK", ROOT / config["boot"]))
    utility = Path(os.environ.get("OS9_TOOL", ROOT / ".sources/toolshed/build/unix/os9/os9"))
    binary = Path(os.environ.get("XROAR", "~/xroar/bin/xroar")).expanduser()
    roms = Path(os.environ.get("COCO_ROMS", "/home/muriloq/ebdt/web-emulators/coco"))
    coco3 = config["machine"] == "coco3"
    firmware = Path(os.environ.get("COCO3_ROM", ROOT / ".tools/coco3/coco3-complete.rom")) if coco3 else roms / "extbas11.rom"
    required = [boot, utility, binary, firmware, roms / "disk11.rom"]
    if not coco3:
        required += [roms / "bas13.rom"]
    for path in required:
        if not path.is_file():
            raise RunnerError(f"missing OS-9 prerequisite: {path}; run tools/setup_os9.py")
    defaults = execution_limits(profile, {})
    limits = [execution_limits(profile, vector) for vector in vectors]
    completion_trap = config["completion"] == "native" and os.environ.get("OS9_COMPLETION_TRAP", "1") != "0"
    (folder / "os9-runtime.json").write_text(json.dumps(dict(boot=str(boot),
        boot_sha256=hashlib.sha256(boot.read_bytes()).hexdigest(), xroar=str(binary), xroar_sha256=hashlib.sha256(binary.read_bytes()).hexdigest(), utility=str(utility),
        **defaults, vector_limits=limits, relocation_probe=relocate, profile=profile,
        configuration=config, completion_trap=completion_trap, firmware_sha256=hashlib.sha256(firmware.read_bytes()).hexdigest(),
        additional_modules={str(p):hashlib.sha256(Path(p).read_bytes()).hexdigest() for p in additional_modules}), indent=2) + "\n")
    results = []
    def run_vector(job):
        sequence, vector, padded = job
        work = folder / f"vector-{sequence:03}"
        work.mkdir()
        record = dict(input=vector.get("input", []), expected=vector.get("expected"), layout="padded" if padded else "normal", profile=profile)
        limit = limits[(sequence - 1) % len(vectors)]
        record.update(limit)
        try:
            active_observer = observer
            if "keyboard_protocol" in vector:
                from os9_input import keys_for, observe
                keys_for(vector)
                if observer is not None:
                    raise RunnerError("keyboard input and resource observers require separate runs")
                active_observer = lambda remote: observe(remote, vector, work / "keyboard-observer.json", legacy_keyboard=not coco3)
            disk = work / ("test" + config.get("disk_suffix", ".dsk"))
            shutil.copyfile(boot, disk)
            (work / "input").write_bytes(bytes.fromhex(vector["stdin_hex"]) if "stdin_hex" in vector else b"".join(n.to_bytes(2, "big") for n in vector["input"]))
            completion = b'/dd/cmds/finish\r' if config["completion"] == "native" else b'echo DONE >/dd/done\r'
            (work / "startup").write_bytes(vector.get("startup_prefix", "").encode()+b'runner </dd/input >/dd/output\r' + completion)

            def tool(*args, required=True):
                run = subprocess.run([str(utility), *map(str, args)], capture_output=True, timeout=10)
                with (work / "disk.log").open("ab") as log:
                    log.write(repr(args).encode() + b"\n" + run.stdout + run.stderr)
                if required and run.returncode:
                    raise RunnerError(f"os9 {args[0]} exited {run.returncode}; see {work / 'disk.log'}")
                return run.returncode

            # The stock Tandy L2 disk has only 35 KiB free. Large debug
            # executables otherwise fill it before status/done can be written.
            # Remove only unused BASIC interpreters from this private copy.
            if profile == "tandy-l2" and ((folder / "test.os9").stat().st_size > 24000 or vector.get("reserve_std_space")):
                record["media_adjustment"] = {"reason": "reserve room for debug executable and result files",
                                               "removed": ["CMDS/basic09", "CMDS/runb"]}
                for name in record["media_adjustment"]["removed"]:
                    tool("del", str(disk) + "," + name)

            for source, dest in [(folder / "test.os9", "CMDS/regression"),
                                 (folder / ("runner-padded.os9" if padded else "runner.os9"), "CMDS/runner"),
                                 (work / "input", "input"), (work / "startup", config["startup"])]:
                tool("copy", "-r", source, str(disk) + "," + dest)
            for index,(name,value) in enumerate(vector.get("input_files",{}).items()):
                if Path(name).name!=name or name in ("", ".", "..", "input", "output", "status", "done", "locations", "errors", config["startup"]):
                    raise RunnerError("invalid or reserved fixture filename")
                fixture=work/("fixture-"+str(index));fixture.write_bytes(bytes.fromhex(value))
                tool("copy","-r",fixture,str(disk)+","+name)
            for source in additional_modules:
                source = Path(source)
                tool("copy", "-r", source, str(disk) + ",CMDS/" + source.name)
                tool("attr", "-q", "-e", "-pe", "-pr", str(disk) + ",CMDS/" + source.name)
            if config["completion"] == "native":
                tool("copy", "-r", folder / "finish.os9", str(disk) + ",CMDS/finish")
                tool("attr", "-q", "-e", "-pe", "-pr", str(disk) + ",CMDS/finish")
            if padded:
                tool("copy", "-r", folder / "padding.os9", str(disk) + ",CMDS/padding")
                tool("attr", "-q", "-e", "-pe", "-pr", str(disk) + ",CMDS/padding")
            for name in ["regression", "runner"]:
                tool("attr", "-q", "-e", "-pe", "-pr", str(disk) + ",CMDS/" + name)
            args = [str(binary), "-c", "/dev/null", "-machine", config["machine"], "-machine-cpu", "6809", "-ram", str(config["ram_kib"]),
                    "-extbas", str(firmware),
                    "-cart", "rsdos", "-cart-rom", str(roms / "disk11.rom"), "-ui", "null", "-ao", "null",
                    "-no-ratelimit", "-load-fd0", str(disk.resolve()), "-type", "DOS\r", "-timeout", str(limit["simulated_seconds"])]
            if completion_trap:
                # Quit gracefully only after finish closes the completion file.
                # XRoar saves dirty virtual disks on exit. The usual file/exit/
                # output/location checks still determine the test outcome.
                args += ["-trap", "read=0xff7e", "-trap-range", "1", "-trap-timeout", "0.01"]
            if not coco3:
                args += ["-bas", str(roms / "bas13.rom")]
            with (work / "xroar.log").open("w") as log:
                log.write(repr(args) + "\n"); log.flush()
                if active_observer is None:
                    run = subprocess.run(args, stdout=log, stderr=subprocess.STDOUT, timeout=limit["wall_seconds"])
                else:
                    from coco import Remote, startup_lease
                    import socket,time
                    with startup_lease():
                        with socket.socket() as listener:
                            listener.bind(("127.0.0.1",0));port=listener.getsockname()[1]
                        args += ["-gdb","-gdb-ip","127.0.0.1","-gdb-port",str(port),"-gdb-pseudo-regs"]
                        run = subprocess.Popen(args,stdout=log,stderr=subprocess.STDOUT)
                        remote=None
                        try:
                            deadline=time.monotonic()+30
                            while remote is None:
                                if run.poll() is not None:raise RunnerError("XRoar exited before GDB attach")
                                try:remote=Remote(port)
                                except ConnectionRefusedError:
                                    if time.monotonic()>deadline:raise TimeoutError("OS-9 profiler GDB attach")
                                    time.sleep(.05)
                        except BaseException:
                            run.kill();run.wait();raise
                    try:
                        record["resources"]=active_observer(remote)
                        if remote.command('D')!='OK':raise RunnerError("GDB detach failed")
                        run.wait(timeout=limit["wall_seconds"])
                    finally:
                        remote.close()
                        if run.poll() is None:run.kill();run.wait()
            if run.returncode:
                raise RunnerError(f"XRoar exited {run.returncode}")
            files = {}
            for name in dict.fromkeys(["output", "status", "done", "locations", "panic-log", *vector.get("collect_files", [])]):
                if Path(name).name != name or name in ("", ".", ".."):
                    raise RunnerError("result collection requires a flat safe filename")
                if tool("copy", str(disk) + "," + name, work / name, required=False) == 0:
                    files[name] = (work / name).read_bytes()
                elif name in ("output", "status", "done", "locations", "panic-log"):
                    files[name] = b""
            record.update(validator(files, vector) if validator else validate_files(files["output"], files["status"], files["done"], vector))
            if "keyboard_protocol" in vector:
                from os9_input import require_completion
                require_completion(record)
            if record["child_exit"] == 0:
                record["locations"] = validate_locations(files["locations"], config["level"])
                if padded:
                    original = results[sequence - len(vectors) - 1].get("locations", {})
                    keys = ["physical_data", "physical_code"] if coco3 else ["data_base", "code_entry"]
                    if any(record["locations"][key] == original.get(key) for key in keys):
                        raise RunnerError("relocation probe did not move both child code and process data")
        except (TimeoutError, subprocess.TimeoutExpired) as error:
            record.update(status="TIMEOUT", detail=str(error), verified=False)
        except (RunnerError, OSError) as error:
            record.update(status="RUNNER_ERROR", detail=str(error), verified=False)
        (work / "result.json").write_text(json.dumps(record, indent=2) + "\n")
        return record

    # Every vector owns its disk and files. Share the caller's bounded executor
    # across cases, rather than making a long-vector case a serial bottleneck.
    # Padded runs start after their corresponding normal evidence exists.
    def stage(padded):
        start = len(vectors) + 1 if padded else 1
        jobs = [(i, vector, padded) for i, vector in enumerate(vectors, start)]
        return list(executor.map(run_vector, jobs)) if executor else [run_vector(job) for job in jobs]

    results = stage(False)
    if relocate:
        results.extend(stage(True))
    return results
