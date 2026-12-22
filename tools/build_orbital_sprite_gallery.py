#!/usr/bin/env python3
"""Generate an offline Portuguese gallery. Requires Pillow; no source sheets needed."""
import argparse
import base64
from collections import defaultdict
from io import BytesIO
from pathlib import Path

from PIL import Image

from pack_orbital_art import ACTORS, ROOT, frames, pack

MODES = ('pmode4', 'pmode3', 'sg24-orig')
PALETTES = {
    'pmode4': ('#000000', '#ff8000', '#0000ff', '#ffffff'),
    'pmode3': ('#00ff00', '#ffff00', '#0000ff', '#ff0000'),
    'sg24-orig': ('#00ff00', '#ffff00', '#0000ff', '#ff0000',
                  '#ffe0a0', '#00ffff', '#ff00ff', '#ff8000'),
}


def sg_pair(byte):
    """SG24 original: each physical 4x1 pixel uses two vertical sub-bits."""
    ink = PALETTES['sg24-orig'][(byte >> 4) & 7]
    return tuple(ink if byte & mask else '#000000' for mask in (0x0a, 0x05))


def decode(data, size, mode):
    stride = size // (2 if mode == 'sg24-orig' else 4)
    if len(data) != stride * size:
        raise ValueError('incorrect frame length')
    # PMODE 4: eight square 1x1 pixels per byte; even x and x+1 share
    # the artifact color selected by their two bits. PMODE 3 pixels are 2x2;
    # SG24 original pixels occupy 4x1 (without square-pixel row repeats).
    sx, sy = {'pmode4': (2, 1), 'pmode3': (2, 2), 'sg24-orig': (4, 1)}[mode]
    image = Image.new('RGB', (size * 2 if mode == 'pmode4' else size, size))
    pixels = []
    from PIL import ImageColor
    for byte in data:
        colors = sg_pair(byte) if mode == 'sg24-orig' else tuple(
            PALETTES[mode][(byte >> shift) & 3] for shift in (6, 4, 2, 0))
        for color in colors:
            pixels.extend([ImageColor.getrgb(color)] * (2 if mode == 'pmode4' else 1))
    image.putdata(pixels)
    return image if mode == 'pmode4' else image.resize(
        (size * sx, size * sy), Image.Resampling.NEAREST)


def uri(image, kind='PNG', **options):
    stream = BytesIO()
    image.save(stream, format=kind, **options)
    return f'data:image/{kind.lower()};base64,' + base64.b64encode(stream.getvalue()).decode('ascii')


def generate(output):
    groups = {mode: defaultdict(list) for mode in MODES}
    for mode in MODES:
        packed = pack(mode)
        assert len(packed) == (4864 if mode == 'sg24-orig' else 2432)
        offset = 0
        for actor, pose, size in frames():
            length = size * size // (2 if mode == 'sg24-orig' else 4)
            image = decode(packed[offset:offset + length], size, mode)
            groups[mode][actor].append((pose, offset, image))
            offset += length
        assert offset == len(packed)
    sections = []
    for actor in ACTORS:
        name = actor.split('/')[-1].title()
        source = ('invaders.webp' if actor.startswith('invaders/') else
                  'dragon-1.webp a dragon-3.webp' if actor == 'dragon' else f'{actor}-sheet.webp')
        columns = []
        for mode in MODES:
            entries = groups[mode][actor]
            sequence = [0, 1, 2, 1] if actor == 'dragon' else list(range(len(entries)))
            images = [entries[i][2] for i in sequence]
            animation = uri(images[0], 'GIF', save_all=True, append_images=images[1:],
                            duration=160, loop=0, disposal=2, optimize=False)
            def tag(url, image, alt, css):
                w, h = image.size
                return f'<img class="{css}" src="{url}" width="{w*3}" height="{h*3}" alt="{alt}">'
            stills = ''.join('<figure>' + tag(uri(im), im, f'{name}, quadro {pose}, {mode}', 'frame') +
                             f'<figcaption>Quadro {pose} · <code>0x{offset:04X}</code></figcaption></figure>'
                             for pose, offset, im in entries)
            label = {'pmode4': 'PMODE 4', 'pmode3': 'PMODE 3', 'sg24-orig': 'SG24 original'}[mode]
            colors = PALETTES[mode]
            names = {
                'pmode4': ('Preto', 'Laranja', 'Azul', 'Branco'),
                'pmode3': ('Verde', 'Amarelo', 'Azul', 'Vermelho'),
                'sg24-orig': ('Verde', 'Amarelo', 'Azul', 'Vermelho',
                              'Bege', 'Ciano', 'Magenta', 'Laranja'),
            }[mode]
            if mode == 'sg24-orig':
                colors = ('#000000', *colors)
                names = ('Preto (fundo)', *names)
            palette = '<div class="palette"><h4>Paleta disponível</h4><ul>' + ''.join(
                f'<li><span class="swatch" style="background:{color}" aria-hidden="true"></span>'
                f'{color_name} <code>{color.upper()}</code></li>'
                for color_name, color in zip(names, colors)) + '</ul></div>'
            columns.append(f'<div class="mode"><h3>{label}</h3>' +
                           tag(animation, images[0], f'{name}, animação em {label}', 'animation') +
                           '<p>Sequência: ' + ' → '.join(str(i+1) for i in sequence) +
                           f' · 160 ms/quadro</p><div class="frames">{stills}</div>{palette}</div>')
        sections.append(f'<section><h2>{name}</h2><p>Origem: <code>{source}</code></p>' +
                        '<div class="comparison">' + ''.join(columns) + '</div></section>')
    html = '''<!doctype html><html lang="pt-BR"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Orbital Patrol — Galeria de sprites</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#101621;color:#e7eef9;font:16px system-ui,sans-serif}
main{max-width:1600px;margin:auto;padding:24px}h1{font-size:2rem}p{color:#bdcbe0;line-height:1.6}
section{border-top:1px solid #415069;margin-top:32px;padding-top:16px}
.comparison{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:16px}
.mode{background:#1c2636;border-radius:12px;padding:16px;overflow:auto}
img{image-rendering:pixelated;display:block;max-width:none}.animation{margin:16px 0}
.frames{display:flex;flex-wrap:wrap;gap:16px}figure{margin:0}figcaption{font-size:13px;margin-top:8px}
.palette{margin-top:24px;border-top:1px solid #415069;padding-top:8px}
.palette h4{margin:8px 0}.palette ul{display:flex;flex-wrap:wrap;gap:10px 16px;list-style:none;padding:0}
.palette li{display:flex;align-items:center;gap:6px;font-size:13px}.palette code{color:#bdcbe0}
.swatch{display:inline-block;width:20px;height:20px;border:1px solid #8290a5;flex-shrink:0}
@media(max-width:1000px){.comparison{grid-template-columns:1fr}}
</style><main><h1>Orbital Patrol · Galeria de sprites</h1>
<p>8 sprites · 29 quadros por modo · 87 quadros estáticos · 24 GIFs animados.
Imagens decodificadas dos bytes empacotados do jogo; ampliação nítida de 3× sobre as proporções físicas.</p>
<p>PMODE 4: resolução 256×192, pixels físicos 1×1. O pixel em x par e seu vizinho
x+1 compartilham a cor determinada pelo par de bits: preto, laranja, azul ou branco
(fase de cor fixa).
PMODE 3: pixels físicos 2×2, fundo verde. SG24 original: pixels físicos 4×1,
cor compartilhada por par, máscaras 0x0A e 0x05; fundo preto.
Os GIFs usam 160 ms por quadro para inspeção. Página autônoma, disponível offline.</p>
''' + ''.join(sections) + '</main></html>\n'
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(html, encoding='utf-8')
    print(f'{output}: 87 quadros estáticos, 24 GIFs')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument('--output', type=Path, default=ROOT / 'build/orbital-sprite-gallery/index.html')
    generate(parser.parse_args().output)
