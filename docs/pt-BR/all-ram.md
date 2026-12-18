[Português](../pt-BR/all-ram.md) · [English](../en/all-ram.md)

# Aplicações all-RAM com retorno ao BASIC

O perfil `hdbdos-64k` executa num CoCo 1/2 com 64 KiB, preservando a área de trabalho do HDB-DOS/Disk BASIC. A ROM fica desmapeada durante a aplicação. Operações de disco, streams e chamadas de firmware compatíveis mapeiam a ROM temporariamente por gates em RAM baixa. O retorno normal e `coco_runtime::process::exit` restauram ROM, pilha, página direta e máscaras IRQ/FIRQ originais do BASIC. A saída por `process::exit` não executa destrutores: faça flush e feche recursos antes.

```sh
python3 tools/cargo_coco.py --manifest-path examples/all-ram/Cargo.toml --target decb --all-ram --release --output build/all-ram-demo
python3 tools/cargo_coco.py --manifest-path examples/all-ram/Cargo.toml --target decb --memory-profile hdbdos-64k --release --features cache6 --output build/all-ram-demo6
```

Monte `test.dsk` no Disk BASIC ou num drive virtual HDB-DOS e execute `RUN"TEST"`. Veja [empacotamento HDB-DOS](../hdbdos.md). O exemplo mostra `ALL-RAM SWAP OK` e retorna ao BASIC. Ele cria `RUST.SWP`; para repetir use uma imagem nova ou remova explicitamente esse arquivo de exemplo com `KILL"RUST.SWP"`. A criação não trunca arquivos existentes.

## Orçamento de memória

All-RAM altera o mapeamento; não fornece uma alocação livre de 65536 bytes. Registradores de hardware, RAM do firmware, tela, loader, pilha e página direta precisam de reservas.

| Perfil | Página direta | Região para código/dados/BSS/heap estático | Orçamento |
|---|---|---|---:|
| `--all-ram` | `$2700–$27FF`, DP=`$27` | `$2800–$FDFF` | 54784 bytes = 53,5 KiB |
| `--all-ram --console-buffer` | `$3F00–$3FFF`, DP=`$3F` | `$4000–$FDFF` | 48640 bytes = 47,5 KiB |

Com buffers de console reservados, o framebuffer fica em `$0E00–$25FF` (6144 bytes) e o canvas retido em `$2600–$37FF` (4608 bytes), fora da região de 47,5 KiB. Sem essa opção, não suponha que essas posições estejam livres: o programa BASIC usa RAM baixa. Cache, metadados e arenas do alocador colocados na BSS consomem o orçamento da aplicação. A pilha fica separada em RAM baixa.

`memory-layout.json` informa reservas, fim da aplicação vinculada, bytes ainda não atribuídos e fim dos gates ROM. Os bytes não atribuídos não são um alocador automaticamente configurado. O linker rejeita BSS além de `$FE00` ou código executado com ROM mapeada em/ acima de `$8000`. Este perfil conservador reserva `$FE00–$FFFF`.

## Loader e chamadas de serviço

O launcher carrega `BANK.BIN` e lê `PROGRAM.DAT` em registros de acesso aleatório de 256 bytes. Um pequeno gate ASM seleciona RAM, copia cada registro e restaura ROM antes de voltar ao BASIC. Depois de fechar o arquivo, o trampoline de entrada seleciona RAM; o CRT existente inicializa BSS e chama a entrada Rust. O binário DECB original permanece no diretório de build. A [referência dos registradores SAM](https://lomont.org/software/misc/coco/Lomont_CoCoHardware.pdf) documenta o mapeamento no hardware.

Mapear ROM oculta a RAM da aplicação a partir de `$8000`. Gates, sua pilha ativa e auxiliares libc necessários ficam abaixo desse limite. Transferências de disco/streams usam um buffer intermediário de 256 bytes; teclado, joystick e matemática BASIC usam wrappers com parâmetros em RAM baixa. A RAM é selecionada novamente antes de tocar buffers altos ou retornar ao código alto. Escrever em `$FFDE` diretamente de uma função alta não constitui uma chamada ROM válida. Outro serviço ROM precisa de wrapper e tratamento de parâmetros revisados; uma closure Rust arbitrária na RAM alta não pode executar com ROM mapeada.

São atendidos: streams/arquivos do runtime, console nativo, console/vídeo bitmap com buffers reservados, consulta de teclado, joysticks e matemática BASIC. `Firmware::claim` e verificações de assinatura usam validação compatível com banking. O driver passa `cfg(coco_all_ram)` às dependências Rust; não o defina manualmente com outro loader.

IRQ/FIRQ permanecem mascaradas durante a aplicação. Os instaladores de interrupção compatíveis com BASIC retornam `UnsupportedSource` nesse perfil. Ele não instala um backend nativo de interrupções all-RAM; fontes NMI externas ficam fora do contrato. Firmware e filesystem exigem uso exclusivo e não podem ser chamados de handlers. Preserve a área de trabalho baixa e feche arquivos antes de retornar ao BASIC.

## Aplicações std comuns

O caminho std já usa all-RAM por padrão; agora compartilha staging e wrappers nativos com Cargo/no_std:

```sh
python3 tools/build_std.py --platform decb --output build/std-all-ram
python3 tools/cargo_std.py --manifest-path examples/std-hello/Cargo.toml --sysroot build/std-all-ram/sysroot --release --output build/std-all-ram-hello
```

Esse perfil inicia pelo BASIC, fora de um sistema operacional. `--all-ram` com `--target os9` ou `--target rom` é rejeitado. OS-9 administra seus próprios mapeamentos. A qualificação atual usa CoCo 1/2 de 64 KiB no XRoar; não é validação em hardware físico ou CoCo 3.

## Verificação

```sh
python3 tools/test_all_ram.py --output build/all-ram-check
```

Imagens privadas novas testam Disk BASIC e HDB-DOS separadamente. A suíte verifica bytes inicializados na RAM alta antes da execução, código acima de `$8000`, BSS alta zerada, arquivos de 40/96 KiB com caches de 6/8 KiB, incluindo offsets acima de 65535, cada byte persistido, preservação do launcher, restauração de pilha/DP/máscaras e teclas reais H/L/Q no viewer de 51 colunas. Os artefatos originais permanecem inalterados. A suíte participa dos gates CI smoke/full.

Veja [armazenamento em disco](swap.md) e o [fonte completo](../../examples/all-ram/src/lib.rs).
