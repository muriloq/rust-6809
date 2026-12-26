"""Font license files retained in both demo disk formats (never loaded into RAM)."""
from pathlib import Path
import hashlib,json
ROOT=Path(__file__).resolve().parents[1]
def disk_files():
 license=(ROOT/'crates/coco-graphics/fonts/tiny5-mono/OFL.txt').read_text().replace('\n','\r').encode()
 notice=('Udzu 3x3 microfont: public domain, dedicated by u/Udzu.\r'
  'https://www.reddit.com/r/PixelArt/comments/ppcd19/comment/necekzz/\r'
  'rust-coco 5x7: original MIT OR Apache-2.0 font with compact cedillas.\r\r'
  'Another Tiny Pixel Font (3x5) by Alasse Earfalas: CC0-1.0.\r'
  'https://alasseearfalas.itch.io/another-tiny-pixel-font-mono-3x5\r'
  'Original native pixel outlines retained; PT-BR accents added in extra rows.\r\r'
  'Tiny5 Mono: Copyright 2026 The Tiny5 Project Authors. OFL-1.1.\r'
  'https://github.com/Gissio/font_Tiny5Mono\r'
  'Bitmap conversion preserves BDF glyphs, accents and descenders.\r'
  'See OFL.TXT for the complete font license.\r').encode()
 return [('OFL.TXT',0,255,license),('FONTS.TXT',0,255,notice)]

def provenance():
 root=ROOT/'crates/coco-graphics'
 return dict(sources=json.loads((root/'fonts/sources.json').read_text()),tables={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest()for p in (root/'src/font/another_tiny.rs',root/'src/font/tiny5_mono.rs',root/'src/font/udzu_3x3.rs',root/'src/font.rs')})
