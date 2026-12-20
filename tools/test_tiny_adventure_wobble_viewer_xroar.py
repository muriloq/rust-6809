#!/usr/bin/env python3
"""Run the standalone Wobblemode viewer in XRoar and inspect its first frame."""
import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

from coco import CoCo  # noqa: E402
from smoke import symbols  # noqa: E402
from std_disk_gate import prepare, release  # noqa: E402
from bench_measure import monitor  # noqa: E402


def run(build: Path, assets: Path, output: Path):
    labels = symbols(build / "game/program.map")
    output.mkdir(parents=True, exist_ok=True)
    disk = output / "test.dsk"
    disk.write_bytes(prepare((build / "test.dsk").read_bytes()))
    os.environ.setdefault("XROAR", str(ROOT / ".tools/xroar-input/bin/xroar"))

    with CoCo(disk, output / "xroar.log", "decb", pseudo_regs=True) as machine:
        remote = machine.remote
        remote.sock.settimeout(10)
        release(remote)
        remote.until(labels["std_banked_start"])
        remote.breakpoint(labels["tiny_game_returned"])
        remote.until(labels["tiny_game_waiting"])
        frame = remote.read(0x81E0, 6144)
        expected = (assets / "SC02-WOBBLE.BIN").read_bytes()[5:-5]
        assert frame == expected, "first full Wobblemode scene was not loaded intact"
        assert monitor(remote, "input version") == "coco-input-v1"
        monitor(remote, "input reset")
        remote.breakpoint(labels["tiny_wobble_scan_done"])
        assert remote.command("c") == "S05"
        assert remote.registers()["b"] == 0, "first field scan should report no key"
        assert remote.command("c") == "S05"
        assert remote.registers()["b"] == 0, "second field did not complete or reported a key"
        scan_done = labels["tiny_wobble_scan_done"]
        remote.breakpoint(scan_done, False)
        remote.until(labels["tiny_game_waiting"])
        remote.breakpoint(scan_done)
        remote.breakpoint(labels["tiny_wobble_stop"])
        remote.breakpoint(labels["tiny_wobble_start"])

        # Reproduce the user's repeated sequence. The first 1 is invalid on
        # BEGINNING; then the path is ENTRY -> BACKPACK -> LIGHT -> RIGHT.
        current_record = 2
        front = 0
        sequence = [
            (49, None),  # invalid at BEGINNING; stay on SC02
            (48, 4),     # ENTRY
            (49, 8),     # BACKPACK
            (48, 10),    # LIGHT
            (49, 14),    # RIGHT
            (49, 17),    # EXAMINE
            (49, 21),    # DAGGER
            (48, 24),    # REVIEW
            (48, 26),    # HAPPEN
        ]
        for key_code, next_record in sequence:
            monitor(remote, "input reset")
            monitor(remote, f"input key {key_code} 1")
            assert remote.command("c") == "S05"
            assert remote.registers()["pc"] == scan_done
            assert remote.registers()["b"] == key_code, f"PIA matrix scan missed {chr(key_code)}"
            monitor(remote, "input reset")
            assert monitor(remote, "input matrix") == "ff ff ff ff ff ff ff ff"
            assert remote.command("c") == "S05"
            assert remote.registers()["pc"] == scan_done
            assert remote.registers()["b"] == 0, "key release scan did not observe release"

            if next_record is None:
                remote.breakpoint(scan_done, False)
                remote.breakpoint(scan_done)
                assert remote.command("c") == "S05"
                assert remote.registers()["pc"] == scan_done
                expected = (assets / f"SC{current_record:02}-WOBBLE.BIN").read_bytes()[5:-5]
                assert remote.read(0x81E0, 6144) == expected
                assert remote.read(0x99E0, 6144) != expected, "invalid choice changed a framebuffer"
                continue

            front ^= 1
            apply = labels["tiny_wobble_apply_frame_b" if front else "tiny_wobble_apply_frame_a"]
            remote.breakpoint(scan_done, False)
            remote.breakpoint(apply)
            assert remote.command("c") == "S05", "loaded scene did not request a VBLANK buffer switch"
            assert remote.registers()["pc"] == apply, "pending SAM base switch was not applied at field sync"
            remote.breakpoint(apply, False)
            remote.breakpoint(scan_done)
            try:
                assert remote.command("c") == "S05"
            except TimeoutError as error:
                remote.sock.sendall(b"\x03")
                signal = remote.response()
                registers = remote.registers()
                raise AssertionError(
                    f"after key {chr(key_code)} expected SC{next_record:02}; "
                    f"SAM switch executed but the following field/key scan did not complete; "
                    f"interrupt={signal}, registers={registers}"
                ) from error
            assert remote.registers()["pc"] == scan_done
            current_record = next_record
            expected = (assets / f"SC{current_record:02}-WOBBLE.BIN").read_bytes()[5:-5]
            shown_at = 0x81E0 if front == 0 else 0x99E0
            assert remote.read(shown_at, 6144) == expected, f"SC{current_record:02} back/front buffer mismatch"
            assert remote.read(0x3E07, 1) == b"\x00", f"file seek/read failed for SC{current_record:02}"
            assert remote.read(0x3E06, 1) == b"\x02"
            assert remote.registers()["pc"] == scan_done
        remote.breakpoint(labels["tiny_wobble_stop"], False)
        remote.breakpoint(labels["tiny_wobble_start"], False)
        # Q must leave Wobblemode through the shutdown routine so Disk BASIC
        # receives its original text SAM base, PIA state, and IRQ masks back.
        remote.breakpoint(scan_done)
        monitor(remote, "input reset")
        monitor(remote, "input key 81 1")
        assert remote.command("c") == "S05"
        assert remote.registers()["pc"] == scan_done
        assert remote.registers()["b"] == ord("Q"), "PIA scan missed Q on exit"
        # The viewer consumes key-up before dispatch, so release Q while paused.
        monitor(remote, "input reset")
        remote.breakpoint(scan_done, False)
        stop_fn = labels["tiny_wobble_stop"]
        remote.breakpoint(stop_fn)
        assert remote.command("c") == "S05"
        assert remote.registers()["pc"] == stop_fn, "Q did not enter Wobblemode shutdown"
        remote.breakpoint(stop_fn, False)
        assert remote.command("c") == "S05"
        assert remote.registers()["pc"] == labels["tiny_game_returned"], "Q did not return to the BASIC caller"
        remote.breakpoint(labels["tiny_game_returned"], False)
        remote.breakpoint(labels["tiny_game_restored"])
        assert remote.command("c") == "S05"
        assert remote.registers()["pc"] == labels["tiny_game_restored"]
        saved_s = int.from_bytes(remote.read(labels["tiny_game_saved_s"], 2), "big")
        assert saved_s == remote.registers()["s"], "original Disk BASIC S was not restored"
        remote.breakpoint(labels["tiny_game_restored"], False)
        remote.breakpoint(labels["std_banked_resume"])
        signal = remote.command("c")
        assert signal == "S05" and remote.registers()["pc"] == labels["std_banked_resume"], (
            f"game did not enter the Disk BASIC exit trampoline: "
            f"signal={signal}, registers={remote.registers()}"
        )
        remote.breakpoint(labels["std_banked_resume"], False)
        remote.write(0x3E10, b"\x00")
        assert remote.command("Z2,3e10,1") == "OK"
        try:
            signal = remote.command("c")
        except TimeoutError as error:
            remote.sock.sendall(b"\x03")
            signal = remote.response()
            regs = remote.registers()
            screen = remote.read(0x0400, 512)
            raise AssertionError(
                f"Disk BASIC did not execute line 130 after game exit: "
                f"signal={signal}, pc={regs['pc']:04x}, s={regs['s']:04x}, "
                f"marker={remote.read(0x3e10, 1).hex()}, screen={screen[:160].hex()}"
            ) from error
        assert signal == "S05", f"unexpected BASIC return signal: {signal}"
        marker = remote.read(0x3E10, 1)
        if marker != b"B":
            screen = bytes(value & 0x7f for value in remote.read(0x0400, 512))
            raise AssertionError(
                f"BASIC line 130 completion marker did not run: marker={marker.hex()}, "
                f"pc={remote.registers()['pc']:04x}, screen={screen!r}"
            )
        assert remote.command("z2,3e10,1") == "OK"

    result = {
        "status": "XROAR_PASS",
        "initial_scene": "BEGINNING",
        "wobblemode_framebuffer_bytes": len(frame),
        "frame_matches_original_asset": True,
        "display_driver": "dual 6 KiB buffers; hidden-frame disk loads and VBLANK-aligned SAM base flips",
        "pmode4_footer": False,
        "physical_keyboard_matrix": "0 and Q recognized by XRoar PIA injection and Rust u8 ABI return B",
        "exit_restore": "Q restored Disk BASIC SAM/PIA/S; BASIC then executed line 130 after EXEC line 120",
        "csv_navigation": "runtime input 1,0,1,0,1,1,1,0,0 checked through HAPPEN / SC26",
        "front_back_buffer_stress": "nine key events with per-scene names, payload, active-buffer and field-sync checks",
    }
    (output / "wobble-viewer-xroar-smoke.json").write_text(json.dumps(result, indent=2) + "\n")
    print("Tiny Adventure Wobblemode viewer XRoar smoke: PASS (full initial frame loaded)")


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument("--build", type=Path, required=True)
    parser.add_argument("--assets", type=Path, default=ROOT / "tiny_adventure/assets")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    build = args.build.resolve()
    output = (args.output or build / "xroar-viewer-smoke").resolve()
    run(build, args.assets.resolve(), output)


if __name__ == "__main__":
    main()
