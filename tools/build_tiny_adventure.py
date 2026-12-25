#!/usr/bin/env python3
"""Build the narrated Goblin Disk BASIC release."""
import argparse
import csv
import hashlib
import io
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import textwrap
import wave
from itertools import groupby
from pathlib import Path
from ebdt_disk import disk_image,read_files
from tiny_adventure_index import pack_story, rust_index, validate_vault
from tiny_adventure_music import SCANLINE_HZ, SNARE_HOLD_FRAMES, SNARE_ROWS, compile_ebdt_score, scanline_phrase, scanline_tone
ROOT=Path(__file__).resolve().parents[1]
OPENING_CAPTION='Come for the gold... Stay as BONES!'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def run(argv,log):
 with log.open('w')as out:subprocess.run([str(x)for x in argv],cwd=ROOT,env=dict(os.environ,COCO_PROJECT_ROOT=str(ROOT)),stdout=out,stderr=subprocess.STDOUT,check=True)

def loadm(payload,address):
 return struct.pack('>BHH',0,len(payload),address)+payload+struct.pack('>BHH',255,0,address)

def opening_caption():
 font=(ROOT/'crates/coco-graphics/src/font/another_tiny.rs').read_text()
 bitmap=re.search(r'pub static BITMAP:\[u8;\d+\]=\[(.*?)\];',font,re.S).group(1)
 glyphs=bytes(int(value,16) for value in re.findall(r'0x[0-9a-fA-F]{2}',bitmap))
 rows=[bytearray(32) for _ in range(24)]
 lines=textwrap.wrap(OPENING_CAPTION,width=16)
 if len(lines)>3:raise ValueError('opening caption exceeds the three-line panel')
 for y,line in zip((1,9,17),lines):
  start=(64-(4*len(line)-1))//2
  for i,char in enumerate(line):
   offset=(ord(char)-32)*6
   for j,bits in enumerate(glyphs[offset:offset+6]):
    for dot in range(3):
     if bits&(0x80>>dot):
      x=start+4*i+dot
      rows[y+j][x//2]|=0x05 if x&1 else 0x0a
 return bytes((0xc0|bits) if bits else 0x80 for row in rows for bits in row)

def encode_voice_silence(pcm):
 encoded=bytearray()
 for byte, run in groupby(pcm):
  count=sum(1 for _ in run)
  if byte==0x88 and count>2:
   full, rest=divmod(count,255)
   encoded.extend(bytes([0,255])*full)
   if rest:
    encoded.extend([0,rest])
  elif byte==0:
   encoded.extend(bytes([0,0])*count)
  else:
   encoded.extend(bytes([byte])*count)
 return bytes(encoded)

def narration(source,ffmpeg,out,port,wide=False):
 rate=round(SCANLINE_HZ/2) if wide else 3930
 filters='highpass=f=100,lowpass=f=1750'
 if wide:
  filters='highpass=f=100,lowpass=f=3450,acompressor=threshold=0.11:ratio=2:attack=8:release=65'
 raw=subprocess.check_output([str(ffmpeg),'-v','error','-i',str(source),'-ac','1','-ar',str(rate),
                              '-af',filters,'-f','u8','pipe:1'])
 if not raw:raise ValueError('empty opening narration')
 fade=rate//40
 peak=max(abs(sample-128) for sample in raw)
 if peak==0:raise ValueError('silent opening narration')
 samples=[max(0,min(15,round(8+(sample-128)*7*min(i,len(raw)-1-i,fade)/(peak*fade))))
          for i,sample in enumerate(raw)]
 if len(samples)%2:samples.append(8)
 pcm=bytes((a<<4)|b for a,b in zip(samples[::2],samples[1::2]))
 payload=encode_voice_silence(pcm) if wide else pcm
 if wide and len(pcm)>0x7f00:
  raise ValueError('expanded opening narration exceeds the upper RAM buffer')
 (out/'goblin-voice.pcm').write_bytes(payload)
 (out/'goblin-caption.sg24').write_bytes(opening_caption())
 binary=out/'goblin-voice.bin'
 flags=['--define=GOBLIN_WIDE_VOICE=1',f'--define=GOBLIN_VOICE_BYTES={len(pcm)}'] if wide else []
 run([ROOT/'.sources/lwtools/lwasm/lwasm','--6809','--format=raw',*flags,f'--includedir={out}',
      f'--includedir={AUDIO_ASM}',
      f'--symbol-dump={out/"goblin-voice.sym"}',f'--output={binary}',port/'goblin_voice.asm'],out/'voice-build.log')
 player=binary.read_bytes()
 if 0x3400+len(player)>0x7e00:raise ValueError('opening narration exceeds safe BASIC RAM')
 if wide:
  write_scanline_wav(out/'opening-voice.wav',bytes(sample*16 for sample in samples),rate)
 return loadm(player,0x3400),dict(source=source.name,sha256=sha(source),samples=len(samples),sample_rate=rate,
                                 caption=OPENING_CAPTION,codec='pcm4-silence-rle' if wide else 'pcm4')

ASSETS = ROOT / "examples/goblin/assets"
PORT = ROOT / "examples/goblin"
AUDIO_ASM = ROOT / "crates/coco-runtime/asm/audio"
DRIVER_SOURCES = {
    "wobble_console.S": ROOT / "crates/coco-video/asm/wobble_console.S",
    "wobble_scanline_probe.inc": ROOT / "crates/coco-video/asm/wobble_scanline_probe.inc",
    "wobble.rs": ROOT / "crates/coco-video/src/wobble.rs",
    "pmode4_40.inc": ROOT / "crates/coco-console/asm/pmode4_40.inc",
    "music_ebdt.inc": AUDIO_ASM / "music_ebdt.inc",
    "music_full.inc": AUDIO_ASM / "music_full.inc",
}
MIDI = ASSETS / "originals/fpimport-mutopia-0c256a809b5af1fa-in-the-hall-of-the-mountain-king.mid"
NARRATION = ASSETS / (
    "originals/ElevenLabs_2026-12-21T00_32_01_Alistair - Wizened Storyteller_pvc_s50_sim75_v4.mp3"
)
LOCAL_FFMPEG = ROOT / "build/goblin-voice-tools/imageio_ffmpeg/binaries/ffmpeg-linux-x86_64-v7.0.2"
CROP_OFFSET = 48 * 32
FRAME_BYTES = 144 * 32


def read_scene_asset(path, context):
    try:
        data = path.read_bytes()
    except OSError as error:
        raise ValueError(f"{context}: cannot read {path}: {error.strerror}") from error
    if len(data) != 6154 or data[:5] != b'\0\x18\0\x0e\0' or data[-5:] != b'\xff\0\0\0\0':
        raise ValueError(f"{context}: {path} must contain a 6144-byte DECB image at $0E00")
    return data[5 + CROP_OFFSET:-5]


def prepare_pictures(directory, entries):
    frames = []
    records = []
    for index, entry in enumerate(entries):
        number, tag = entry["image"], entry["tag"]
        source = directory / f"SC{number:02}-WOBBLE.BIN"
        pixels = read_scene_asset(source, f"Goblin record {number} ({tag})")
        digest = hashlib.sha256(pixels).hexdigest()
        frames.append(pixels)
        records.append(dict(
            display="wobblemode-bottom-144", container=f"raw {FRAME_BYTES}-byte frame in WOBBLE.DAT",
            compressed_bytes=FRAME_BYTES, stored_bytes=FRAME_BYTES, compressed_sha256=digest,
            uncompressed_bytes=FRAME_BYTES, tag=tag, record=number, source=source.name,
            disk="WOBBLE.DAT", bundle_index=index, bundle_offset=index * FRAME_BYTES,
            source_y=48, display_lines=144, sha256=digest,
        ))
    title = read_scene_asset(directory / "title-goblin-king-console-wobblemode.BIN", "Goblin title")
    pictures = [
        ("WOBBLE.DAT", 1, 0, b"".join(frames)),
        ("TITLE.DAT", 2, 0, loadm(title, 0x0fe0)),
    ]
    return pictures, records


def load_story(source):
    data = (source / "story.csv").read_bytes(), (ASSETS / "story.pt-BR.csv").read_bytes()
    english, portuguese = (
        list(csv.reader(io.StringIO(locale.decode("utf-8"), newline=""), delimiter=";"))
        for locale in data
    )
    if len(english) != len(portuguese):
        raise ValueError("translation record count differs")
    for en, pt in zip(english, portuguese):
        if len(en) != 4 or len(pt) != 4 or (en[0], en[1], en[3]) != (pt[0], pt[1], pt[3]):
            raise ValueError("translation changed row fields, record types, tags or health")
        pt[2].encode("latin1")
    return data


def write_scanline_wav(path, samples, rate=round(SCANLINE_HZ)):
    with wave.open(str(path), "wb") as audio:
        audio.setparams((1, 1, rate, 0, "NONE", "not compressed"))
        audio.writeframes(samples)


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument("--source", type=Path, default=ASSETS,
                        help="Directory containing the English story.csv")
    parser.add_argument("--wobble-assets", type=Path, default=ASSETS)
    parser.add_argument("--ebdt-music", type=Path, default=ROOT.parent / "ebdt",
                        help="EBDT checkout containing the CoCo MIDI parser")
    parser.add_argument("--midi", type=Path, default=MIDI)
    parser.add_argument("--waveform", choices=("bowed-string", "triangle"), default="bowed-string")
    scanline = parser.add_mutually_exclusive_group()
    scanline.add_argument("--scanline-tone", action="store_true", help="play an experimental premixed tone in the game")
    scanline.add_argument("--scanline-music", action="store_true", help="play a premixed phrase at one sample per visible scanline")
    parser.add_argument("--narration", type=Path, default=NARRATION)
    parser.add_argument("--wide-voice", action=argparse.BooleanOptionalAction, default=True,
                        help="use the 7.85 kHz opening (default); --no-wide-voice selects 3.93 kHz")
    parser.add_argument("--ffmpeg", default=shutil.which("ffmpeg") or
                        (str(LOCAL_FFMPEG) if LOCAL_FFMPEG.is_file() else None))
    parser.add_argument("--sysroot", type=Path, default=ROOT / "build/std-tiny-adventure4-min/sysroot")
    parser.add_argument("--output", type=Path, default=ROOT / "build/goblin")
    args = parser.parse_args()
    if not args.ffmpeg:
        parser.error("FFmpeg is required to encode the opening narration. Use --ffmpeg.")
    if (args.scanline_tone or args.scanline_music or args.waveform != "bowed-string") and args.output.resolve() == ROOT / "build/goblin":
        parser.error("Specify a separate --output for an audio experiment.")
    if args.scanline_music and args.midi.resolve() != MIDI.resolve():
        parser.error("--scanline-music uses the first theme phrase of the supplied Goblin score.")

    try:
        stories = load_story(args.source)
        index_source, indexes = rust_index(*stories)
        validate_vault(indexes[0])
        pictures, image_records = prepare_pictures(args.wobble_assets, indexes[0])
        packed, packed_index = pack_story(stories, indexes)
        score, snare_frames = ("", []) if args.scanline_tone or args.scanline_music else compile_ebdt_score(
            args.ebdt_music.resolve(), args.midi, add_snare=args.midi.read_bytes() == MIDI.read_bytes(),
            waveform=args.waveform,
        )
    except (OSError, ValueError) as error:
        parser.error(str(error))

    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    project = out / "source"
    (project / "src").mkdir(parents=True)
    for filename in ["Cargo.toml", "Cargo.lock", "build.rs"]:
        shutil.copyfile(PORT / filename, project / filename)
    for filename, source in DRIVER_SOURCES.items():
        shutil.copyfile(source, project / "src" / filename)
    shutil.copyfile(PORT / "game_wobble_console.rs", project / "src/main.rs")
    manifest = project / "Cargo.toml"
    manifest.write_text(manifest.read_text().replace("../../crates/", str(ROOT / "crates") + "/"))
    for name, data in zip(["story.csv", "story.pt-BR.csv"], stories):
        (project / name).write_bytes(data)
    (project / "src/story_index.rs").write_text(index_source)
    (project / "src/packed_index.rs").write_text(packed_index)
    if args.scanline_music:
        samples, sequence, assembly = scanline_phrase(args.ebdt_music.resolve(), args.midi, args.waveform)
        (project / "src/scanline_phrase.inc").write_text(assembly)
        (out / "scanline-phrase.bin").write_bytes(samples)
        (out / "scanline-phrase.json").write_text(json.dumps(sequence) + "\n")
        phrase = bytearray()
        advanced = False
        previous = 124
        for fields, offset in sequence:
            for _ in range(fields):
                field = samples[offset:offset + 192]
                if not advanced:
                    field = bytes([previous]) + field[:-1]
                previous = field[-1]
                phrase.extend(field + bytes([previous]) * 70)
                advanced = not advanced
        write_scanline_wav(out / "scanline-phrase.wav", bytes(phrase))
    elif args.scanline_tone:
        samples, assembly = scanline_tone(args.waveform)
        (project / "src/scanline_tone.inc").write_text(assembly)
        (out / "scanline-tone.bin").write_bytes(samples)
        frequency = round(SCANLINE_HZ)
        period = bytes(sample + 4 for sample in samples[:32])
        preview = (period * ((2 * frequency + len(period) - 1) // len(period)))[:2 * frequency]
        write_scanline_wav(out / "scanline-tone.wav", preview)
    else:
        (project / "src/music_score.inc").write_text(score)
    (out / "story-index.json").write_text(json.dumps(dict(zip(["en", "pt-BR"], indexes)), indent=2) + "\n")

    sysroot = args.sysroot.resolve()
    meta = sysroot.parent / "build.json"
    abi_sources = (
        "runtime/std_banked.c", "crates/coco-runtime/src/fs.rs", "crates/coco-runtime/src/io.rs",
    )
    config = json.loads(meta.read_text()) if meta.exists() else None
    if config and not (config["heap_bytes"] == 4096 and config["banked"] and config.get("minimal_panic")):
        parser.error("Goblin requires a 4 KiB heap all-RAM std sysroot with minimal panic")
    recorded = config.get("source_sha256", {}) if config else {}
    if any(recorded.get(source) != sha(ROOT / source) for source in abi_sources):
        run([sys.executable, "tools/build_std.py", "--heap-bytes", "4096", "--minimal-panic",
             "--output", sysroot.parent], out / "std-build.log")
    run([sys.executable, "tools/cargo_std.py", "--manifest-path", manifest, "--release",
         "--sysroot", sysroot, "--output", out / "game", "--console-buffer", "--link-only"], out / "game-build.log")

    audio, opening = narration(args.narration.resolve(), args.ffmpeg, out, PORT, args.wide_voice)
    pictures.extend([("SCENES.DAT", 1, 0, packed), ("VOICE.BIN", 2, 0, audio)])
    disk = out / "game/test.dsk"
    files = read_files(disk.read_bytes())
    launcher = files["TEST.BAS"]
    basic = launcher["data"]
    assert basic.startswith(b'10 PCLEAR 7\r')
    prefix = (b'10 PCLEAR 5\r12 CLEAR 200,&H33FF\r'
              b'14 LOADM "TITLE.DAT":LOADM "VOICE.BIN":EXEC &H3400\r16 CLEAR 200,&H3EFF:PCLEAR 7\r')
    before, after = (prefix + basic.split(b'\r', 1)[1]).split(b'\r130 ', 1)
    launcher["data"] = (
        before + b'\r125 IF PEEK(&H2829)=2 THEN DRIVE 0:DOS'
        b'\r127 IF PEEK(&H2829)=1 THEN GOTO 10\r130 ' + after
    )
    # Rename in place in the directory order to reproduce the release image.
    files = {"GOBLIN.BAS" if name == "TEST.BAS" else name: file for name, file in files.items()}
    boot_file = out / "goblin-boot.bin"
    run([ROOT / ".sources/lwtools/lwasm/lwasm", "--6809", "--format=raw",
         f"--output={boot_file}", PORT / "goblin_boot.asm"], out / "boot-build.log")
    image = disk_image([(n, f["type"], f["ascii"], f["data"]) for n, f in files.items()] + pictures,
                       boot_track=boot_file.read_bytes())
    game_disk = out / "goblin.dsk"
    game_disk.write_bytes(image)
    decoded = read_files(image)
    for name, _, _, data in pictures:
        assert decoded[name]["data"] == data
    disk.unlink()  # Keep only the packaged Goblin release disk.
    (out / "images.json").write_text(json.dumps(image_records, indent=2) + "\n")
    report = dict(
        status="BUILT", narration=opening,
        music="scanline test tone" if args.scanline_tone else "In the Hall of the Mountain King",
        music_frames=int(score.splitlines()[0].rsplit(maxsplit=1)[1]) if score else 0,
        midi_sha256=sha(args.midi) if score or args.scanline_music else None,
        waveform=args.waveform.replace("-", " "), pcm_percussion=bool(snare_frames),
        scanline_tone=args.scanline_tone,
        scanline_music=args.scanline_music,
        snare_rows=list(SNARE_ROWS) if snare_frames else [], snare_frames=snare_frames,
        snare_hold_frames=SNARE_HOLD_FRAMES if snare_frames else 0,
        source_repository="https://github.com/emicastro/tiny_adventure",
        story_sha256=hashlib.sha256(stories[0]).hexdigest(),
        portuguese_story_sha256=hashlib.sha256(stories[1]).hexdigest(),
        languages=["pt-BR", "en"], heap_bytes=4096,
        display="144-line Wobblemode crop (source rows 48-191) + 48-line PMODE4 40-column console footer",
        colors="Wobblemode upper scene with PMODE4 40-column green-on-dark-green console (CSS0)",
        storage="packed bilingual SCENES.DAT; cropped Wobblemode scenes and a separate title",
        images=image_records, story_index=indexes,
        compression=dict(format="raw-wobblemode", container_header_bytes=0),
        image_staging_reserved_console_bytes=1792, basic_string_top=0x3eff,
        game_disk_sha256=sha(game_disk),
        source_sha256={str(f.relative_to(PORT)): sha(f) for f in PORT.iterdir() if f.is_file()},
        library_source_sha256={
            str(f.relative_to(ROOT)): sha(f) for f in [
                *DRIVER_SOURCES.values(), AUDIO_ASM / "pcm4_wobble.asm",
                ROOT / "crates/coco-console/src/document.rs",
                ROOT / "crates/coco-console/src/pmode4_40.rs",
            ]
        },
    )
    (out / "manifest.json").write_text(json.dumps(report, indent=2) + "\n")
    print(game_disk)


if __name__ == "__main__":
    main()
