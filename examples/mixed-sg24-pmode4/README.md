# SG24 + PMODE 4/40 raster prototype

## Português

Protótipo para **CoCo 1/2 NTSC**, Disk BASIC ou HDB-DOS. Uma única tela usa
SG24 nas primeiras 144 linhas e PMODE 4 nas últimas 48. O rodapé contém quatro
linhas de 40 colunas, com fonte 5×7, passo horizontal de 6 pixels e vertical
de 10 pixels. Minúsculas e acentos pt-BR são preservados. **Q** retorna ao BASIC.

```sh
python3 tools/build_mixed_sg24_pmode4.py --image build/tiny-adventure-sg24-images-final/SC01.BIN --output build/mixed-demo
python3 tools/test_mixed_sg24_pmode4.py --build build/mixed-demo --output build/mixed-demo-check --storage hdbdos-floppy
```

Monte `build/mixed-demo/test.dsk` no drive 0 e execute `RUN"TEST"`.
A imagem pode ser um arquivo raw SG24 canônico de 6.144 bytes ou o mesmo
conteúdo com cabeçalho DECB LOADM em `$0E00`. O rodapé substitui o quarto
inferior da imagem; não redimensiona nem deforma os três quartos superiores.

| Região | Endereços | Formato |
|---|---|---|
| Imagem, linhas 0–143 | `$0E00..$1FFF` | SG24, 64×144 pixels nativos |
| Rodapé, linhas 144–191 | `$2000..$25FF` | PMODE 4, 256×48 pixels |
| Diagnóstico | `$2600..$2603` | fase atual e contador de quadros |
| Programa e fonte | `$4000` em diante | Rust/ASM, ROM permanece mapeada |

O BASIC carrega a imagem e o executável antes da exibição. O Rust desenha
somente o rodapé usando `coco-graphics`. A rotina ASM usa FS e HS da PIA para
mudar AG/GM em cada quadro, mantendo o SAM no modo 6 e a base de vídeo fixa.
Ela conta 213 pulsos HS e usa uma espera final curta para gravar o modo antes
dos pixels ativos da linha 144. No CoCo, HS chega invertido à PIA.

Este protótipo mantém IRQ/FIRQ mascaradas e ocupa a CPU no sincronismo. Não
faz chamadas ao DOS ou à ROM dentro da rotina raster; Q é lido diretamente
na matriz do teclado. Ao sair, restaura PIA, modo/endereço de vídeo do BASIC,
DP, máscaras de interrupção e registradores preservados pela ABI. A imagem
e o texto são estáticos. A integração com o jogo precisará coordenar pausas
para disco e atualizações do texto. PAL e CoCo 3 não estão qualificados.

O teste nativo verifica os 6.144 bytes, 64 quadros consecutivos e a restauração
do BASIC. O teste de navegador também verifica a imagem efetivamente exibida:
9.216 pixels SG24 e 12.288 pixels PMODE 4 por captura, em três capturas.
A rede é desativada antes de abrir o disco local no navegador.

## English

An **NTSC CoCo 1/2** proof for Disk BASIC/HDB-DOS: 144 SG24 scanlines followed
by 48 PMODE 4 scanlines, sharing a 6,144-byte framebuffer. The footer provides
40 columns and four rows with the standard 5×7 font, 6×10 cells and Portuguese
accents. The source picture is cropped by the footer. **Q** restores BASIC.
Build and run with the commands above, then `RUN"TEST"` in drive 0.

Rust draws the static footer through `coco-graphics`; ASM switches VDG AG/GM
using the PIA sync signals every field. SAM mode 6 and the framebuffer base
stay fixed. IRQ/FIRQ remain masked, the raster loop owns the CPU and no ROM
or disk calls run during display. Keyboard Q is scanned directly. Exit
restores the PIA controls, BASIC display, direct page, interrupt masks and
callee-preserved registers. PAL/CoCo 3 and live game integration are not yet
qualified. A game must coordinate disk pauses and text updates with this loop.

Native tests check all bytes, 64 successive fields and BASIC restoration.
Browser tests additionally sample every SG24 pixel and every PMODE 4 pixel
in three rendered frames, verifying that the actual split is at line 144.
