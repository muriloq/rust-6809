Wobblemode / Tiny Adventure

PT-BR
16 imagens completas, 256 x 192, sem recorte. Originais preservados.
SCnn-WOBBLE.raw: framebuffer de 6.144 bytes (192 linhas x 32 bytes).
SCnn-WOBBLE.BIN: o framebuffer com cabecalho DECB LOADM em $0E00.
SCnn corresponde ao numero da situacao usado pelos arquivos SG24.
SCnn-WOBBLE.png: previa da media de dois campos do Wobblemode.
contact-sheet.png: todas as 16 previas.
A previa nao simula cintilacao nem todos os efeitos de video composto.
Wobblemode exige rotina propria de exibicao; estes dados nao sao SG24 comum.
O viewer standalone usa os BINs e os carrega a partir de WOBBLE.DAT.
manifest.json registra origem, associacao, verificacao e hashes dos arquivos.

title-goblin-king-wobblemode.raw/.BIN/.png: conversao Wobblemode da arte de titulo
enviada pelo usuario. title-goblin-king-source.png preserva a imagem original;
title-goblin-king-256x192.png e o ajuste de enquadramento usado na conversao.
O BIN carrega o framebuffer em $0E00. A previa mostra a media dos campos.

EN
16 complete images, resized to 256 x 192 without cropping. Originals unchanged.
SCnn-WOBBLE.raw: 6,144-byte framebuffer. SCnn-WOBBLE.BIN: DECB LOADM
wrapper loaded at $0E00. SCnn matches the existing SG24 situation number.
SCnn-WOBBLE.png: preview averaged from both Wobblemode fields.
PNG previews average both Wobblemode fields; they do not reproduce flicker or
all composite-video effects. A dedicated Wobblemode display driver is required.
The standalone viewer bundles the BIN payloads into WOBBLE.DAT.
title-goblin-king-wobblemode.raw/.BIN/.png are the converted title artwork.
title-goblin-king-source.png preserves the supplied source; the 256x192 PNG
records the fitted image used by the converter. The BIN loads at $0E00.

O arquivo title-goblin-king-console-wobblemode.BIN foi ajustado para caber
inteiro no painel de 256 x 144 do seletor de idioma. O empacotador inclui
as ultimas 144 linhas em TITLE.DAT no disco wobble-console.
