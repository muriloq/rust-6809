#!/usr/bin/env python3
"""Fetch pinned sources/tools and install XRoar. All compiler tools stay local."""
import argparse
import concurrent.futures
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
LOCK = json.loads((ROOT / "toolchain.lock.json").read_text())


def run(args, cwd=ROOT, **kwargs):
    print("+", " ".join(map(str, args)), flush=True)
    subprocess.run(list(map(str, args)), cwd=cwd, check=True, **kwargs)


def fetch(url, path, sha256=None):
    path = Path(path)
    if not path.exists():
        part = path.with_suffix(path.suffix + ".part")
        print("Downloading", url, flush=True)
        urllib.request.urlretrieve(url, part)
        part.replace(path)
    if sha256:
        digest = hashlib.file_digest(path.open("rb"), "sha256").hexdigest() if hasattr(hashlib, "file_digest") else hashlib.sha256(path.read_bytes()).hexdigest()
        if digest != sha256:
            raise RuntimeError(f"checksum mismatch: {path}; remove it and retry")
    return path


def source(name, url, sha):
    archive = fetch(url, ROOT / ".tools" / name, sha)
    dest = ROOT / ".sources" / name.split(".")[0]
    marker = dest / ".source-sha256"
    if not marker.exists():
        dest.mkdir(parents=True, exist_ok=True)
        run(["tar", "xf", archive, "--strip-components=1", "-C", dest])
        marker.write_text(sha + "\n")
    elif marker.read_text().strip() != sha:
        raise RuntimeError(f"source pin mismatch: {dest}")
    return dest


def bootstrap():
    manifest = dict(line.split("=", 1) for line in (ROOT / ".sources/rust/src/stage0").read_text().splitlines() if "=" in line)
    prefix = ROOT / ".tools/bootstrap"
    marker = prefix / ".stage0-revision"
    revision = manifest["compiler_git_commit_hash"]
    if marker.exists() and marker.read_text().strip() == revision:
        return
    for component in ["rustc", "cargo", "rust-std"]:
        name = f"{component}-beta-x86_64-unknown-linux-gnu"
        relative = f"dist/{LOCK['rust_bootstrap_date']}/{name}.tar.xz"
        archive = fetch("https://static.rust-lang.org/" + relative, ROOT / ".tools" / (name + ".tar.xz"), manifest[relative])
        dest = ROOT / ".tools/bootstrap-src" / component
        dest.mkdir(parents=True, exist_ok=True)
        run(["tar", "xf", archive, "--strip-components=1", "-C", dest])
        run(["bash", dest / "install.sh", "--prefix=" + str(prefix), "--disable-ldconfig"])
    marker.write_text(revision + "\n")


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument("--xroar-prefix", type=Path, default=Path.home() / "xroar")
    parser.add_argument("--skip-xroar", action="store_true")
    parser.add_argument("--jobs", type=int, default=4)
    args = parser.parse_args()
    for name in [".tools", ".sources", "build"]:
        (ROOT / name).mkdir(exist_ok=True)
    jobs = [
        ("rust.tar.gz", f"https://codeload.github.com/rust-lang/rust/tar.gz/{LOCK['rust']}", LOCK["rust_source_sha256"]),
        ("llvm.tar.gz", f"https://codeload.github.com/markrvmurray/llvm-mc6809/tar.gz/{LOCK['llvm_mc6809']}", LOCK["llvm_source_sha256"]),
        ("mc6809.tar.xz", f"https://github.com/markrvmurray/llvm-mc6809/releases/download/{LOCK['llvm_mc6809_release']}/mc6809-toolchain-{LOCK['llvm_mc6809_release']}-linux-x86_64.tar.xz", LOCK["linux_x86_64_toolchain_sha256"]),
        ("xroar.tar.gz", f"https://www.6809.org.uk/xroar/dl/xroar-{LOCK['xroar']}.tar.gz", LOCK["xroar_archive_sha256"]),
    ]
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(lambda job: source(*job), jobs))
    # GitHub source archives exclude this git submodule. Pin it independently.
    backtrace = ROOT / ".sources/rust/library/backtrace"
    if not (backtrace / "Cargo.toml").exists():
        backtrace.mkdir(parents=True, exist_ok=True)
        archive = fetch(f"https://codeload.github.com/rust-lang/backtrace-rs/tar.gz/{LOCK['rust_backtrace']}", ROOT / ".tools/backtrace.tar.gz", LOCK["rust_backtrace_sha256"])
        run(["tar", "xf", archive, "--strip-components=1", "-C", backtrace])
    bootstrap()
    venv = ROOT / ".tools/venv"
    if not (venv / "bin/python").exists():
        run([sys.executable, "-m", "venv", venv])
    run([venv / "bin/pip", "install", "cmake==3.31.6", "ninja==1.11.1.3"])
    if not args.skip_xroar:
        prefix = args.xroar_prefix.expanduser().resolve()
        src = prefix / "src"
        src.mkdir(parents=True, exist_ok=True)
        if not (src / "configure").exists():
            run(["tar", "xf", ROOT / ".tools/xroar.tar.gz", "--strip-components=1", "-C", src])
        build = ROOT / "build/xroar"
        build.mkdir(exist_ok=True)
        run([src / "configure", "--prefix=" + str(prefix), "--without-gtk2", "--without-gtk3", "--without-alsa", "--without-pulse"], cwd=build)
        run(["make", f"-j{args.jobs}"], cwd=build)
        run(["make", "install"], cwd=build)
        run([prefix / "bin/xroar", "-version"])


if __name__ == "__main__":
    main()
