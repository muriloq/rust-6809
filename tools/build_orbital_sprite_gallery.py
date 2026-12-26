#!/usr/bin/env python3
"""Generate an offline Portuguese gallery. Requires Pillow; no source sheets needed."""
import argparse
import base64
from collections import defaultdict
from io import BytesIO
from pathlib import Path

from PIL import Image

from pack_orbital_art import ACTORS, PMODE3_ALTERNATE_SPRITES, PMODE3_ENEMIES, PMODE4_ENEMIES, ROOT, frames, pack

MODES = ('pmode4', 'pmode3', 'sg24-orig', 'sg24-x4')
PALETTES = {
    'pmode4': ('#000000', '#ff8000', '#0000ff', '#ffffff'),
    'pmode3': ('#00ff00', '#ffff00', '#0000ff', '#ff0000'),
    'pmode3-alternate': ('#ffe0a0', '#00ffff', '#ff00ff', '#ff8000'),
    'sg24-orig': ('#00ff00', '#ffff00', '#0000ff', '#ff0000',
                  '#ffe0a0', '#00ffff', '#ff00ff', '#ff8000'),
}


def sg_pair(byte):
    """SG24 original: each physical 4x1 pixel uses two vertical sub-bits."""
    ink = PALETTES['sg24-orig'][(byte >> 4) & 7]
    return tuple(ink if byte & mask else '#000000' for mask in (0x0a, 0x05))


def decode(data, size, mode, *, alternate_palette=False):
    stride = size // (2 if mode.startswith('sg24') else 4)
    if len(data) != stride * size:
        raise ValueError('incorrect frame length')
    # Gallery PMODE 4 cells are square: one color sample per packed pair.
    # PMODE 3 pixels are 2x2; original SG24 pixels are 4x1.
    sx, sy = {'pmode4': (1, 1), 'pmode3': (2, 2), 'sg24-orig': (4, 1), 'sg24-x4': (4, 4)}[mode]
    image = Image.new('RGB', (size, size))
    pixels = []
    from PIL import ImageColor
    palette = 'pmode3-alternate' if alternate_palette else mode
    for byte in data:
        colors = sg_pair(byte) if mode.startswith('sg24') else tuple(
            PALETTES[palette][(byte >> shift) & 3] for shift in (6, 4, 2, 0))
        pixels.extend(ImageColor.getrgb(color) for color in colors)
    image.putdata(pixels)
    return image if mode == 'pmode4' else image.resize(
        (size * sx, size * sy), Image.Resampling.NEAREST)


def uri(image, kind='PNG', **options):
    stream = BytesIO()
    image.save(stream, format=kind, **options)
    return f'data:image/{kind.lower()};base64,' + base64.b64encode(stream.getvalue()).decode('ascii')


def generate(output, modes=MODES, *, original_colors=False, alternate_palette=False):
    modes = tuple(dict.fromkeys(modes))
    if alternate_palette and (modes != ('pmode3',) or original_colors):
        raise ValueError('the alternate palette requires the PMODE 3 game artwork')
    groups = {mode: defaultdict(list) for mode in modes}
    for mode in modes:
        packed = pack(mode, original_colors=original_colors, alternate_palette=alternate_palette)
        assert len(packed) == (4864 if mode.startswith('sg24') else 2432)
        offset = 0
        for actor, pose, size in frames():
            length = size * size // (2 if mode.startswith('sg24') else 4)
            image = decode(packed[offset:offset + length], size, mode, alternate_palette=alternate_palette)
            groups[mode][actor].append((pose, offset, image))
            offset += length
        assert offset == len(packed)
    sections = []
    for actor in ACTORS:
        name = actor.split('/')[-1].title()
        source = ('invaders.webp' if actor.startswith('invaders/') else
                  'dragon-1.webp a dragon-3.webp' if actor == 'dragon' else f'{actor}-sheet.webp')
        columns = []
        for mode in modes:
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
            label = {'pmode4': 'PMODE 4', 'pmode3': 'PMODE 3', 'sg24-orig': 'SG24 original', 'sg24-x4': 'SG24 ×4'}[mode]
            palette_mode = 'sg24-orig' if mode.startswith('sg24') else mode
            colors = PALETTES[palette_mode]
            names = {
                'pmode4': ('Preto', 'Laranja', 'Azul', 'Branco'),
                'pmode3': ('Verde', 'Amarelo', 'Azul', 'Vermelho'),
                'sg24-orig': ('Verde', 'Amarelo', 'Azul', 'Vermelho',
                              'Bege', 'Ciano', 'Magenta', 'Laranja'),
            }[palette_mode]
            if mode.startswith('sg24'):
                colors = ('#000000', *colors)
                names = ('Preto (fundo)', *names)
            if not original_colors:
                if mode == 'pmode3':
                    names = ('Verde', 'Amarelo', 'Azul (fundo)', 'Vermelho')
                elif mode.startswith('sg24'):
                    colors, names = ('#000000', '#ffe0a0'), ('Preto (fundo)', 'Branco (tinta única)')
            if alternate_palette:
                colors = PALETTES['pmode3-alternate']
                names = ('Creme (fundo)', 'Ciano', 'Magenta', 'Laranja')
            palette = '<div class="palette"><h4>Paleta dos sprites</h4><ul>' + ''.join(
                f'<li><span class="swatch" style="background:{color}" aria-hidden="true"></span>'
                f'{color_name} <code>{color.upper()}</code></li>'
                for color_name, color in zip(names, colors)) + '</ul></div>'
            enemy_source = {'pmode3': PMODE3_ENEMIES, 'pmode4': PMODE4_ENEMIES}.get(mode)
            frame_source = (enemy_source.name if enemy_source and not original_colors
                            and actor != ACTORS[-1] else source)
            if alternate_palette:
                frame_source = PMODE3_ALTERNATE_SPRITES.name
            columns.append(f'<div class="mode"><h3>{label}</h3>' +
                           f'<p>Origem do desenho: <code>{frame_source}</code></p>' +
                           tag(animation, images[0], f'{name}, animação em {label}', 'animation') +
                           '<p>Sequência: ' + ' → '.join(str(i+1) for i in sequence) +
                           f' · 160 ms/quadro</p><div class="frames">{stills}</div>{palette}</div>')
        sections.append(f'<section><h2>{name}</h2>' +
                        '<div class="comparison">' + ''.join(columns) + '</div></section>')
    count = len(list(frames()))
    descriptions = {
        'pmode4': 'PMODE 4: resolução 256×192, pixels físicos 1×1. O pixel em x par e seu vizinho x+1 compartilham a cor determinada pelo par de bits: preto, laranja, azul ou branco (fase de cor fixa). Cada par é mostrado em uma célula quadrada: 16×16 (Dragon: 32×32).',
        'pmode3': 'PMODE 3: pixels físicos 2×2, fundo verde; cores verde, amarelo, azul e vermelho.',
        'sg24-orig': 'SG24 original: pixels físicos 4×1. Cor compartilhada por par, máscaras 0x0A e 0x05; fundo preto.',
        'sg24-x4': 'SG24 ×4: pixels 4×4, com cada linha original repetida quatro vezes. Cor compartilhada por par; fundo preto.',
    }
    if not original_colors:
        descriptions.update({
            'pmode3':'PMODE 3: sprites verdes, amarelos e vermelhos sobre fundo azul, com pixels físicos 2×2.',
            'sg24-orig':'SG24 original: uma única tinta branca (buff) sobre preto, pixels físicos 4×1.',
            'sg24-x4':'SG24 ×4: uma única tinta branca (buff) sobre preto; cada linha repetida quatro vezes.',
        })
    if alternate_palette:
        descriptions['pmode3'] = 'PMODE 3 (CSS=1): ciano, magenta e laranja sobre fundo creme.'
    intro = (f'{len(ACTORS)} sprites · {count} quadros por modo · '
             f'{count*len(modes)} quadros estáticos · {len(ACTORS)*len(modes)} GIFs animados. '
             'Imagens decodificadas dos bytes empacotados do jogo; ampliação nítida de 3×.')
    html = '''<!doctype html><html lang="pt-BR"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Orbital Patrol — Galeria de sprites</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#101621;color:#e7eef9;font:16px system-ui,sans-serif}
main{max-width:2000px;margin:auto;padding:24px}h1{font-size:2rem}p{color:#bdcbe0;line-height:1.6}
section{border-top:1px solid #415069;margin-top:32px;padding-top:16px}
.comparison{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:16px}
.mode{background:#1c2636;border-radius:12px;padding:16px;min-width:0}
img{image-rendering:pixelated;display:block;max-width:100%;height:auto}.animation{margin:16px 0}
.frames{display:flex;flex-wrap:wrap;gap:16px}figure{margin:0;min-width:0;max-width:100%}figcaption{font-size:13px;margin-top:8px}
.palette{margin-top:24px;border-top:1px solid #415069;padding-top:8px}
.palette h4{margin:8px 0}.palette ul{display:flex;flex-wrap:wrap;gap:10px 16px;list-style:none;padding:0}
.palette li{display:flex;align-items:center;gap:6px;font-size:13px}.palette code{color:#bdcbe0}
.swatch{display:inline-block;width:20px;height:20px;border:1px solid #8290a5;flex-shrink:0}
@media(max-width:1900px){.comparison{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media(max-width:950px){.comparison{grid-template-columns:1fr}}
</style><main><h1>Orbital Patrol · Galeria de sprites</h1>
''' + f'<p>{intro}</p>\n' + ''.join(f'<p>{descriptions[mode]}</p>\n' for mode in modes) + '''
<p>Os GIFs usam 160 ms por quadro para inspeção. Página autônoma, disponível offline.</p>
''' + ''.join(sections) + '</main></html>\n'
    if not original_colors and all(mode.startswith('sg24') for mode in modes):
        html=html.replace('Galeria de sprites','Galeria de sprites monocromáticos')
    html = html.replace('repeat(4,minmax(0,1fr))', f'repeat({min(4,len(modes))},minmax(0,1fr))')
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(html, encoding='utf-8')
    print(f'{output}: {count*len(modes)} quadros estáticos, {len(ACTORS)*len(modes)} GIFs')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument('--output', type=Path, default=ROOT / 'build/orbital-sprite-gallery/index.html')
    parser.add_argument('--modes', nargs='+', choices=MODES, default=MODES)
    parser.add_argument('--original-colors', action='store_true', help='show preserved original color art')
    parser.add_argument('--alternate-palette', action='store_true', help='show the CSS=1 PMODE 3 sprites')
    args = parser.parse_args()
    if args.alternate_palette and (args.modes != ['pmode3'] or args.original_colors):
        parser.error('--alternate-palette requires --modes pmode3 and the game artwork')
    generate(args.output, args.modes, original_colors=args.original_colors,
             alternate_palette=args.alternate_palette)
