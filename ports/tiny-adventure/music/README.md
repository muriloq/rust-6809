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
