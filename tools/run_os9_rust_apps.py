#!/usr/bin/env python3
"""Build the Rust OS-9 applications and optionally run DrPitre's guest fixtures."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "benchmarks/os9-apps"
RUST = ROOT / "build/rust/host/stage1/bin/rustc"
TARGET = ROOT / "targets/mc6809-unknown-os9.json"
SYSROOT = ROOT / "build/sysroot"
SUITE_REVISION = "543c704dfa064e6e43d9062a7da8004849dbb236"
PREFIXES = {"uniq": "uq", "dgrep": "dg", "ed": "ed", "cb": "cb", "lb": "lb", "ppc": "pp", "uemacs": "um"}
CONFIG_IDS = {"0": "rs00", "2": "rs02", "s": "rsos", "z": "rsoz"}


def digest(path):
    with path.open("rb") as file:
        sha = hashlib.sha256()
        for block in iter(lambda: file.read(1 << 20), b""):
            sha.update(block)
    return sha.hexdigest()


def run(command, folder, env, log):
    argv = list(map(str, command))
    with log.open("ab") as file:
        file.write((json.dumps(argv) + "\n").encode())
        file.flush()
        subprocess.run(argv, cwd=folder, env=env, stdout=file, stderr=subprocess.STDOUT,
                       check=True, timeout=120)


def build(folder, application, name, level, driver, fixture, env, stack):
    folder.mkdir(parents=True)
    archive = folder / ("lib" + application + ".a")
    module = folder / name
    assembly = [
        RUST, "-Zunstable-options", "--target", TARGET, "--sysroot", SYSROOT, "--edition=2024",
        "-Cpanic=abort", "-Ccodegen-units=1", f"-Copt-level={level}",
        "-Adead_code", "--check-cfg=cfg(os9_fixture_clock)", "--crate-type=staticlib",
    ]
    if fixture:
        assembly += ["--cfg", "os9_fixture_clock"]
    log = folder / "commands.log"
    run([*assembly, SOURCE / f"{application}.rs", "-o", archive], folder, env, log)
    run([driver, "-mcpu=mc6809", f"-Wl,--defsym=__stack_size={stack}",
         f"-Wl,-Map={module}.map", "-o", module, archive], folder, env, log)
    return {"module": str(module), "sha256": digest(module), "module_bytes": module.stat().st_size}


def verify_suite(suite):
    command = ["git", "-C", suite]
    revision = subprocess.check_output([*command, "rev-parse", "HEAD"], text=True).strip()
    if revision != SUITE_REVISION:
        raise ValueError(f"expected DrPitre's suite at {SUITE_REVISION}")
    subprocess.run([*command, "diff", "--quiet", "HEAD", "--", "tools", "benchmarks/os9-apps",
                    "patches/vbcc-array-offset"], check=True)
    for artifact in ("llvm/OS9-RUNTIME.json", "toolchain/bin/os9",
                     "sources/markrvmurray-usim/usim09pt", "sources/nitros9/recipes/picothing/l2/bench.dsk"):
        if not (suite / "build" / artifact).is_file():
            raise ValueError(f"build the pinned application environment first: {artifact}")


def run_fixtures(suite, output, modes, apps, env):
    # Reuse the pinned runner's disk construction, startup scripts, OS-9
    # module validation, and output checks. Only the app-build branch changes.
    guest = output / "guest"
    tools = guest / "tools"
    staged = guest / "build"
    tools.mkdir(parents=True)
    staged.mkdir()
    for folder in ("benchmarks", "patches"):
        (guest / folder).symlink_to(suite / folder, target_is_directory=True)
    for folder in ("llvm", "sources", "cmoc-os9", "toolchain", "vbcc"):
        (staged / folder).symlink_to(suite / "build" / folder, target_is_directory=True)
    for path in (suite / "tools").iterdir():
        if path.is_file() and path.name != "run-os9-apps.py":
            (tools / path.name).symlink_to(path)

    runner = (suite / "tools/run-os9-apps.py").read_text()
    branch = """                if compiler == 'cmoc':
                    objects = []
"""
    rust_branch = """                if compiler == 'rust':
                    manifest = json.loads((ROOT.parent / 'build-manifest.json').read_text())
                    product = manifest['modules'][config][app]
                    original = Path(product['module'])
                    if digest(original) != product['sha256']:
                        raise ValueError('Rust OS-9 module differs from build manifest')
                    run(['cp', str(original), name], folder)
                    row['source_file'] = 'benchmarks/os9-apps/' + app + '.rs'
                    row['prepared_source_sha256'] = manifest['rust_sources'][app + '.rs']
                    row['prepared_sources_sha256'] = manifest['rust_sources']
                elif compiler == 'cmoc':
                    objects = []
"""
    if runner.count(branch) != 1:
        raise ValueError("the pinned application build branch changed")
    runner = runner.replace(branch, rust_branch)
    position = "APPLICATIONS = "
    configurations = [(CONFIG_IDS[level], f"Rust -O{level}", "rust", level) for level in modes]
    runner = runner.replace(position, f"CONFIGURATIONS += {configurations!r}\n{position}", 1)
    runner = runner.replace("    verify_provider(", "    report['compiler'] = 'Rust OS-9 applications'\n"
                            "    report['compiler_versions']['Rust'] = os.environ['RUST_APP_VERSION']\n"
                            "    verify_provider(", 1)
    script = tools / "run-os9-apps.py"
    script.write_text(runner)
    options = [arg for level in modes for arg in ("--configuration", CONFIG_IDS[level])]
    selected = [arg for app in apps for arg in ("--application", app)]
    return subprocess.run(
        ["python3", script, "--json", output / "fixtures.json", *options, *selected],
        cwd=guest, env=env,
    ).returncode


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--suite", type=Path, help="built DrPitre checkout; runs the original fixture matrix")
    parser.add_argument("--output", type=Path, required=True, help="new directory for modules and evidence")
    parser.add_argument("--linker-driver", type=Path, help="override the OS-9 Clang driver")
    parser.add_argument("--app", action="append", choices=PREFIXES)
    parser.add_argument("--optimization", action="append", choices=CONFIG_IDS)
    parser.add_argument("--stack", type=int, default=3072, help="OS-9 stack reservation in bytes")
    args = parser.parse_args()
    if not 1024 <= args.stack <= 8192:
        parser.error("--stack must be between 1024 and 8192")
    output = args.output.resolve()
    suite = args.suite.resolve() if args.suite else None
    if suite:
        verify_suite(suite)
    if args.linker_driver:
        # Keep the OS-9 name when the driver is a multi-target symlink.
        driver = args.linker_driver.absolute()
    elif suite:
        driver = suite / "build/llvm/bin/mc6809-os9-clang"
    else:
        driver = ROOT / "tools/mc6809-os9-clang"
    modes = list(dict.fromkeys(args.optimization or ["2"]))
    apps = list(dict.fromkeys(args.app or PREFIXES))
    env = dict(os.environ, RUSTC_BOOTSTRAP="1", PYTHONDONTWRITEBYTECODE="1")
    env.setdefault("SDL_VIDEODRIVER", "dummy")
    env.setdefault("SDL_AUDIODRIVER", "dummy")
    env["RUST_APP_VERSION"] = subprocess.check_output([RUST, "--version"], env=env, text=True).strip()
    if suite:
        env["GITHUB_SHA"] = SUITE_REVISION

    output.mkdir(parents=True)
    manifest = {
        "rustc_version": env["RUST_APP_VERSION"],
        "rustc_sha256": digest(RUST),
        "llvm_backend_sha256": digest(ROOT / "build/llvm/lib/libLLVM.so.24.0git"),
        "linker_driver": str(driver),
        "linker_driver_sha256": digest(driver),
        "rust_sources": {file.name: digest(file) for file in sorted(SOURCE.glob("*.rs"))},
        "fixture_clock": suite is not None,
        "stack_bytes": args.stack,
        "modules": {},
    }
    for level in modes:
        config = CONFIG_IDS[level]
        manifest["modules"][config] = {}
        for app in apps:
            folder = output / f"O{level}" / app
            name = PREFIXES[app] + config if suite else app
            try:
                result = build(folder, app, name, level, driver, suite is not None, env, args.stack)
            except (OSError, subprocess.SubprocessError) as error:
                parser.exit(1, f"Rust -O{level} {app}: {error}; see {folder / 'commands.log'}\n")
            manifest["modules"][config][app] = result
            print(f"Rust -O{level} {app}: {result['module_bytes']} bytes", flush=True)
    (output / "build-manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    if suite:
        return run_fixtures(suite, output, modes, apps, env)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
