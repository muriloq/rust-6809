#!/usr/bin/env python3
"""Compile/link/validate isolated no_core OS-9 modules; this probe does not execute them.

Exit 2 means structurally valid modules with UNSUPPORTED execution, never PASS.
"""
import json
import os
from pathlib import Path
import shutil
import sys
import time

from smoke import ROOT, StageFailure, command


def main():
    output = ROOT / "build/results/os9-probe"
    if output.exists():
        archive = ROOT / "build/history" / ("os9-probe-" + str(time.time_ns()))
        archive.parent.mkdir(parents=True, exist_ok=True)
        output.rename(archive)
    output.mkdir(parents=True)
    target = ROOT / "targets/mc6809-unknown-os9.json"
    compiler = ROOT / "build/rust/host/stage1/bin/rustc"
    cases = json.loads((ROOT / "tests/cases.json").read_text())
    results = []
    for case in cases:
        if case["id"] not in {"basic_argument", "basic_constant"}:
            continue
        for level in [0, 2]:
            folder = output / case["id"] / f"O{level}"
            folder.mkdir(parents=True)
            result = dict(id=case["id"], opt=level, compiled=False, linked=False,
                          module_valid=False, executed=False, verified=False)
            shutil.copyfile(ROOT / "tests/cases" / (case["id"] + ".rs"), folder / "case.rs")
            shutil.copyfile(ROOT / "tests/adapters/os9.rs", folder / "target.rs")
            (folder / "vectors.json").write_text(json.dumps(case, indent=2) + "\n")
            for index, vector in enumerate(case["vectors"], 1):
                (folder / f"vector-{index}.input").write_bytes(b"".join(n.to_bytes(2, "big") for n in vector["input"]))
                (folder / f"vector-{index}.expected").write_bytes(vector["expected"].to_bytes(4, "big"))
            try:
                command([compiler, "-Zunstable-options", "--edition=2024", "--target", target,
                         "--sysroot", ROOT / "build/sysroot", "-Cpanic=abort", f"-Copt-level={level}",
                         "--crate-name=regression", "--emit=obj,asm,llvm-ir", folder / "target.rs",
                         "--out-dir", folder], folder / "compile.log", "COMPILE_FAIL",
                        env=dict(os.environ, RUSTC_BOOTSTRAP="1"))
                result["compiled"] = True
                command([ROOT / ".sources/mc6809/bin/mc6809-os9-clang", "-mcpu=mc6809", f"-O{level}",
                         ROOT / "tests/adapters/os9.c", ROOT / "tests/adapters/os9_locations.S", folder / "regression.o", "-Wl,--gc-sections",
                         "-Wl,-Map=" + str(folder / "program.map"), "-o", folder / "rustprobe.os9"],
                        folder / "link.log", "ASSEMBLE_OR_LINK_FAIL")
                result["linked"] = True
                command([sys.executable, ROOT / ".sources/llvm/tools/os9-module-check", folder / "rustprobe.os9"],
                        folder / "module-check.log", "ASSEMBLE_OR_LINK_FAIL")
                result.update(module_valid=True, status="UNSUPPORTED",
                              detail="Structural-only probe; use tools/smoke.py --target os9 for core-backed execution")
            except StageFailure as error:
                result.update(status=error.status, detail=error.detail)
            results.append(result)
            (folder / "result.json").write_text(json.dumps(result, indent=2) + "\n")
            print(f"{result['status']:22} {case['id']} O{level}: {result['detail']}", flush=True)
    (output / "summary.json").write_text(json.dumps(results, indent=2) + "\n")
    return 2 if all(r["module_valid"] for r in results) else 1


if __name__ == "__main__":
    sys.exit(main())
