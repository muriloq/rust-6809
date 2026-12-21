"""CoCo execution adapter; GDB approach adapted from EBDT test_xroar_cassette.

EBDT source revision: 629819e6fabc2e5091dc02f315d3b122c7bbabfe.
Generated code is loaded from disk/cartridge, never injected through GDB.
"""
from pathlib import Path
from contextlib import contextmanager
import errno
import os
import random
import socket
import subprocess
import tempfile
import time
import xml.etree.ElementTree as ET

MAILBOX = 0x3E00
READY = 0x6809
DONE = 0x600D
PANIC = 0xDEAD


@contextmanager
def startup_lease():
    """Serialize port reservation through listener acknowledgement across processes."""
    uid = os.getuid() if hasattr(os, "getuid") else 0
    path = Path(tempfile.gettempdir()) / f"rust6809-xroar-startup-{uid}.lock"
    with path.open("a+b") as lease:
        if os.name == "nt":
            import msvcrt
            if lease.seek(0, 2) == 0:
                lease.write(b"\0"); lease.flush()
            lease.seek(0); msvcrt.locking(lease.fileno(), msvcrt.LK_LOCK, 1)
        else:
            import fcntl
            fcntl.flock(lease.fileno(), fcntl.LOCK_EX)
        try:
            yield
        finally:
            if os.name == "nt":
                lease.seek(0); msvcrt.locking(lease.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(lease.fileno(), fcntl.LOCK_UN)


class RunnerError(RuntimeError):
    pass


class TrapError(RunnerError):
    pass


class Remote:
    def __init__(self, port, timeout=10):
        self.sock = socket.create_connection(("127.0.0.1", port), timeout=timeout)
        self.sock.settimeout(timeout)
        self.sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        # recv(1) releases the GIL for every wire byte. Concurrent debuggers
        # then spend most of their time handing the GIL between threads.
        # Keep complete/partial packets buffered; framing/checksums stay below.
        self._rx = b""
        self._rx_offset = 0
        self.command("?")
        # XRoar stops asynchronously on attach. A completed single step is
        # a CPU-thread acknowledgement before inspecting RAM or installing
        # breakpoints; the initial status packet alone is insufficient.
        signal = self.command("s")
        if signal != "S05":
            raise RunnerError(f"GDB attach synchronization failed: {signal}")
        # CoCo 3 GIME/MMU pseudo-registers make this larger than one packet.
        parts = []
        offset = 0
        while True:
            reply = self.command(f"qXfer:features:read:target.xml:{offset:x},400")
            if not reply or reply[0] not in "ml" or (reply[0] == "m" and len(reply) == 1):
                raise RunnerError("invalid GDB target-description chunk")
            parts.append(reply[1:])
            offset += len(reply[1:].encode())
            if reply[0] == "l":
                break
        root = ET.fromstring("".join(parts))
        self.regs = {}
        number = 0
        for reg in root.iter("reg"):
            number = int(reg.get("regnum", number))
            self.regs[reg.get("name")] = (number, int(reg.get("bitsize")))
            number += 1

    def byte(self):
        if self._rx_offset == len(self._rx):
            self._rx = self.sock.recv(4096)
            self._rx_offset = 0
            if not self._rx:
                raise RunnerError("XRoar disconnected")
        value = self._rx[self._rx_offset]
        self._rx_offset += 1
        return value

    def response(self):
        while self.byte() != ord("$"):
            pass
        packet = bytearray()
        while (value := self.byte()) != ord("#"):
            packet.append(value)
        checksum = bytes((self.byte(), self.byte()))
        if int(checksum, 16) != sum(packet) & 255:
            self.sock.sendall(b"-")
            raise RunnerError("GDB response checksum mismatch")
        self.sock.sendall(b"+")
        decoded = bytearray()
        i = 0
        while i < len(packet):
            value = packet[i]
            i += 1
            if value == 125:
                decoded.append(packet[i] ^ 32)
                i += 1
            elif value == 42:
                decoded.extend(bytes((decoded[-1],)) * (packet[i] - 29))
                i += 1
            else:
                decoded.append(value)
        return decoded.decode()

    def command(self, text):
        data = text.encode()
        self.sock.sendall(b"$" + data + b"#" + f"{sum(data) & 255:02x}".encode())
        return self.response()

    def read(self, address, size):
        return b"".join(bytes.fromhex(self.command(f"m{address + offset:x},{min(256, size - offset):x}"))
                        for offset in range(0, size, 256))

    def write(self, address, data):
        reply = self.command(f"M{address:x},{len(data):x}:{data.hex()}")
        if reply != "OK":
            raise RunnerError(f"GDB memory write: {reply}")

    def breakpoint(self, address, enabled=True):
        reply = self.command(f"{'Z' if enabled else 'z'}0,{address:x},1")
        if reply != "OK":
            raise RunnerError(f"GDB breakpoint: {reply}")

    def set_register(self, name, value):
        number, bits = self.regs[name]
        reply = self.command(f"P{number:x}={value:0{bits // 4}x}")
        if reply != "OK":
            raise RunnerError(f"GDB register write {name}: {reply}")

    def registers(self):
        raw = bytes.fromhex(self.command("g"))
        result = {}
        offset = 0
        for name, (_, bits) in sorted(self.regs.items(), key=lambda item: item[1][0]):
            size = bits // 8
            result[name] = int.from_bytes(raw[offset:offset + size], "big")
            offset += size
        return result

    def until(self, address):
        self.breakpoint(address)
        try:
            signal = self.command("c")
            if signal.startswith("S") and signal[1:3] not in ("05",):
                raise TrapError(f"CPU stopped with GDB signal {signal}")
            actual = self.registers().get("pc")
            if actual != address:
                raise RunnerError(f"stopped at {actual!r}, expected ${address:04x}")
        except TimeoutError:
            self.sock.sendall(b"\x03")
            self.response()
            raise
        finally:
            self.breakpoint(address, False)

    def close(self):
        self.sock.close()


class CoCo:
    def __init__(self, artifact, log, kind="decb", attach_delay=0, pseudo_regs=False, input_text="", firmware_rom=None, ide_base=0xff50, startup_poll=0.05, decb_autorun=False):
        self.artifact = Path(artifact).resolve()
        self.log = Path(log)
        self.kind = kind
        self.attach_delay = attach_delay
        self.startup_poll = startup_poll
        self.pseudo_regs = pseudo_regs
        self.input_text = input_text
        self.decb_autorun = decb_autorun
        self.firmware_rom = Path(firmware_rom).resolve() if firmware_rom else None
        self.ide_base = ide_base
        self.remote = None
        self.process = None

    def __enter__(self):
        with startup_lease():
            return self._start()

    def _start(self):
        binary = Path(os.environ.get("XROAR", "~/xroar/bin/xroar")).expanduser()
        roms = Path(os.environ.get("COCO_ROMS", "/home/muriloq/ebdt/web-emulators/coco"))
        for filename in ("bas13.rom", "extbas11.rom"):
            if not (roms / filename).is_file():
                raise RunnerError(f"missing local ROM: {roms / filename}; set COCO_ROMS")
        # Keep listeners outside the usual client ephemeral range. bind(0)
        # followed by close allowed another startup's client to steal the port.
        # The lease stays held until XRoar accepts and acknowledges this client.
        for attempt in range(100):
            port = random.randrange(20000, 30000)
            try:
                with socket.socket() as reserve:
                    reserve.bind(("127.0.0.1", port))
                break
            except OSError as error:
                if error.errno != errno.EADDRINUSE:
                    raise
        else:
            raise RunnerError("no free XRoar debugger listener port")
        args = [str(binary), "-c", "/dev/null", "-machine", "cocous", "-machine-cpu", "6809",
                "-ram", "64", "-bas", str(roms / "bas13.rom"),
                "-extbas", str(roms / "extbas11.rom"), "-ui", "null", "-ao", "null",
                "-no-ratelimit", "-gdb", "-gdb-ip", "127.0.0.1", "-gdb-port", str(port)]
        if self.pseudo_regs:
            args += ["-gdb-pseudo-regs"]
        if self.kind == "decb":
            if not (roms / "disk11.rom").is_file():
                raise RunnerError("missing disk11.rom")
            args += ["-cart", "rsdos", "-cart-rom", str(roms / "disk11.rom")]
            if self.decb_autorun:
                args += ["-run", str(self.artifact)]
            else:
                args += ["-load-fd0", str(self.artifact), "-type", 'RUN"TEST"\r'+self.input_text]
        elif self.kind == "hdbdos-floppy":
            if not self.firmware_rom or not self.firmware_rom.is_file():
                raise RunnerError("HDB-DOS floppy requires its firmware ROM")
            args += ["-cart", "rsdos", "-cart-rom", str(self.firmware_rom),
                     "-load-fd0", str(self.artifact),
                     "-type", 'DRIVE OFF\rDRIVE 0\rDIR\rRUN"TEST"\r'+self.input_text]
        elif self.kind == "hdbdos":
            if not self.firmware_rom or not self.firmware_rom.is_file():
                raise RunnerError("HDB-DOS requires its pinned IDE firmware ROM")
            args += ["-cart", "ide", "-cart-rom", str(self.firmware_rom),
                     "-cart-opt", f"ide-addr={self.ide_base:#x}", "-load-hd0", str(self.artifact),
                     "-type", 'DRIVE ON\rDRIVE 0\rRUN"TEST"\r'+self.input_text]
        else:
            args += ["-run", str(self.artifact)]
        self.output = self.log.open("w")
        self.output.write(repr(args) + "\n"); self.output.flush()
        try:
            self.process = subprocess.Popen(args, stdout=self.output, stderr=subprocess.STDOUT)
            if self.attach_delay:
                time.sleep(self.attach_delay)
            deadline = time.monotonic() + 30
            while True:
                if self.process.poll() is not None:
                    raise RunnerError(f"XRoar exited {self.process.returncode}; see {self.log}")
                try:
                    self.remote = Remote(port)
                    break
                except ConnectionRefusedError:
                    if time.monotonic() >= deadline:
                        raise TimeoutError("XRoar GDB startup")
                    time.sleep(self.startup_poll)
            return self
        except BaseException:
            self.__exit__(None, None, None)
            raise

    def __exit__(self, *args):
        if args and args[0] and self.remote:
            try:
                import json
                registers = self.remote.registers()
                snapshot = {"registers": registers,
                            "mailbox": self.remote.read(MAILBOX, 32).hex(),
                            "stack": self.remote.read(max(0, registers["s"] - 32), 128).hex()}
                self.log.with_suffix(".crash.json").write_text(json.dumps(snapshot, indent=2) + "\n")
            except Exception:
                pass
        if self.remote:
            self.remote.close()
        if self.process:
            self.process.terminate()
            try:
                self.process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait()
        self.output.close()
