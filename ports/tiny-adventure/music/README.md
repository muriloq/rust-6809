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

## Comparação com a trilha do EBDT

```sh
python3 tools/build_tiny_adventure.py --display wobble-console --ebdt-music ~/ebdt --output build/tiny-adventure-ebdt-early-dac-sync
```

- `RUN"TEST"` toca a trilha completa de Pedro Pimenta após a seleção de idioma.
  Os 6.048 quadros a 50 Hz (2 min 01 s) incluem três vozes melódicas e os
  eventos de percussão. A faixa se repete e fica inteira em RAM. Esta versão
  lê o texto dos cenários condensado em `SCENES.DAT` para liberar memória
  para a trilha. O mixer usa as ondas triangulares e as amostras de percussão
  do EBDT. O mixer prepara seis amostras para o rodapé e escreve uma a cada
  oito linhas do console PMODE4, enquanto as amostras do cenário saem a
  cada quatro linhas. Oito amostras adicionais saem durante a espera
  pelo início do cenário, com a mesma cadência de quatro linhas.
  A fase das vozes e a posição da percussão avançam
  durante os intervalos entre essas janelas. IRQ e FIRQ ficam mascaradas
  nas escritas no DAC. A reprodução pausa durante as transições de leitura
  do disco. Nos campos em que o console publica texto, só a janela de
  áudio anterior ao cenário permanece ativa.
- `RUN"MUSICA"` carrega o executável original do disco de comparação do
  EBDT, com a faixa completa. Use **1** para ondas quadradas e ruído ou
  **2** para ondas triangulares e percussão PCM. Reinicie o CoCo entre os
  dois programas para começar com o mesmo estado do BASIC.

A comparação mantém o primeiro teste dentro do jogo. O teste nativo também
muda o mixer e remove as pausas por raster e disco, portanto o resultado
sozinho não isola o efeito de uma IRQ.

```sh
python3 tools/test_tiny_adventure_wobble_console_xroar.py --build build/tiny-adventure-ebdt-early-dac-sync --full-score --terminal
```
