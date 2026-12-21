# Música opcional no CoCo

O modo `wobble-console` pode usar o DAC interno para tocar *In the Hall of
the Mountain King*, de Edvard Grieg. `mountain-king.vt2` é o arranjo Vortex
Tracker fornecido para este porte. O empacotador converte o padrão em comandos
de três canais. O mixer usa ondas quadradas e percussão por LFSR, numa adaptação
do player CoCo de Murilo Saraiva de Queiroz em EBDT
(`CoCo/port/musica_irq.inc` e `musica_player.inc`). Os envelopes do AY não são
emulados. A reprodução pausa durante as leituras de disco e entre os trechos
do campo reservados ao raster.

O player adaptado é distribuído sob GPL-3.0-only. Veja [COPYING](COPYING).
O build que liga esse player inclui código sujeito a essa licença.

```sh
python3 tools/build_tiny_adventure.py --display wobble-console --music --output build/tiny-adventure-mountain-king
```

## Trilha MIDI e narração da abertura

```sh
python3 tools/build_tiny_adventure.py --display wobble-console --ebdt-music ~/ebdt \
  --midi "tiny_adventure/assets/originals/fpimport-mutopia-0c256a809b5af1fa-in-the-hall-of-the-mountain-king.mid" \
  --narration "tiny_adventure/assets/originals/ElevenLabs_2026-12-21T00_32_01_Alistair - Wizened Storyteller_pvc_s50_sim75_v4.mp3" \
  --omit-story-csv --output build/tiny-adventure-goblin-vault-final
```

O empacotador usa FFmpeg para converter a narração fornecida em PCM mono de
4 bits a aproximadamente 3.930 amostras por segundo. O player toca o trecho
completo na abertura. A tela fica preta durante a carga do jogo e volta a
mostrar o título no menu de idiomas. Use `--ffmpeg CAMINHO` se o executável
estiver fora do PATH.

- A abertura mostra a legenda **Come for the gold... Stay as BONES!** em
  SG24 com a fonte Another Tiny Pixel Font, de Alassë Eärfalas (CC0-1.0).
- Nos finais de morte, **0** volta ao título e **1** volta ao BASIC. As setas
  continuam disponíveis para ler a cena final. Na cena `VAULT`, **0** pede
  o disco 2 e **1** volta ao BASIC. Após trocar o disco no drive 0, **Enter**
  aciona o comando `DOS` para carregar um disco 2 inicializável.
- Abra `goblin.dsk` com **File → Run** no XRoar ou use
  `xroar -run goblin.dsk`. O comando `DOS` do Disk BASIC 1.1 inicia
  `GOBLIN.BAS` a partir do disco no drive 0. Também é possível iniciar com
  `RUN"GOBLIN"`. A trilha começa após a escolha do idioma e se repete em RAM.
  `--midi` usa o MIDI fornecido, com até três vozes simultâneas, timbre de
  corda friccionada por tabela de ondas e sem percussão PCM. Passagens com mais
  de três notas preservam o baixo, a melodia e uma nota interna. Sem `--midi`,
  o jogo usa a trilha de Pedro Pimenta, com ondas triangulares e percussão PCM.
  Esta versão
  lê o texto dos cenários condensado em `SCENES.DAT` para liberar memória
  para a trilha. O mixer prepara doze amostras para o rodapé e escreve uma a cada
  quatro linhas do console PMODE4, na mesma cadência do cenário.
  Oito amostras adicionais saem antes do cenário e uma na espera após o
  rodapé.
  A fase das vozes e a posição da percussão avançam
  durante os intervalos entre essas janelas. IRQ e FIRQ ficam mascaradas
  nas escritas no DAC. Antes das leituras de disco o DAC desce até zero
  em oito passos. A faixa pausa durante a leitura e o DAC sobe em oito
  passos antes de voltar a tocar. Nos campos de rolagem, o DAC escreve
  uma amostra a cada bloco de cópia do console, além das oito anteriores
  ao cenário.

A opção experimental `--fast-music` testa uma amostra a cada três linhas no
cenário. O rodapé e as janelas de transição continuam com a cadência anterior.

```sh
python3 tools/test_tiny_adventure_wobble_console_xroar.py --build build/tiny-adventure-goblin-vault-final --full-score --terminal
```
