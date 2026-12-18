[Português](../pt-BR/getting-started.md) · [English](../en/getting-started.md)

# Primeiros passos

Execute os comandos a partir da raiz do repositório. Prepare primeiro o toolchain fixado, seguindo o [README principal](../../README.md). Os exemplos usam o wrapper existente; o Rust instalado no sistema não gera código 6809 sozinho.

Um programa completo contém `Cargo.toml`, uma biblioteca `staticlib`, `#![no_std]`, `extern "C" fn coco_main() -> u16` e um panic handler. Os exemplos retornam zero no sucesso e um código não zero na falha. Consulte [a fonte mínima de I/O](../../examples/runtime-io/src/lib.rs) e seu [manifesto](../../examples/runtime-io/Cargo.toml).

```sh
python3 tools/cargo_coco.py --manifest-path examples/runtime-io/Cargo.toml --target decb --release --output build/demo-io
python3 tools/cargo_coco.py --manifest-path examples/runtime-io/Cargo.toml --target os9 --release --output build/demo-io-os9
```

No Disk BASIC/HDB-DOS, monte `test.dsk` e execute `RUN "TEST"`. No OS-9, copie `test.os9` como `application`, habilite execução e execute o programa no dispositivo apropriado. O empacotamento não comprova execução: os registros de build indicam `NOT_RUN` até um teste do produto.

Para os exemplos que usam RAM de vídeo reservada:

```sh
python3 tools/cargo_coco.py --manifest-path examples/video-hdb/Cargo.toml --target decb --release --console-buffer --output build/demo-video
```

O launcher gerado usa `PCLEAR 7` e `CLEAR 200,&H3EFF`. O framebuffer ocupa `$0E00..$25FF`; o canvas opcional, `$2600..$37FF`. Não carregue manualmente esses produtos sem reservar a memória. A região de programa do DECB continua limitada; builds grandes falham no linker.

## Features

| Crate | Feature | Efeito |
|---|---|---|
| runtime | `alloc`, `hashmap`, `atomics`, `arc` | Serviços opcionais já existentes; ver suporte da plataforma |
| graphics | `fonts` | Fontes ASCII e pt-BR fornecidas, além do tipo de fonte básico |
| graphics | `embedded-graphics` | Implementa `DrawTarget`; padrão desligado |
| console | `video` | Integração com vídeo e glifos VDG nos SG |
| console | `bitmap` | Implica `video`; texto bitmap tipado |
| console | `fonts` | Implica `bitmap`; habilita fontes fornecidas |

Nenhuma feature gráfica é padrão. `os9-level2` nos exemplos escolhe explicitamente o kernel e o dispositivo; nomes como `/term` não identificam o nível do sistema. Os exemplos `video-os9` e `console-native` usam `/term` no Level 1 e `/v1` no Level 2.

Para aplicações fora desta árvore, forneça a ferramenta de montagem através de `COCO_GRAPHICS_CC` e o arquivador através de `COCO_GRAPHICS_AR`, ou indique `COCO_GRAPHICS_ARCHIVE`. No host, os kernels de referência Rust não precisam desse arquivo nativo.

## Copiar um programa OS-9

Use uma cópia gravável de um disco de boot compatível. Com o disco desmontado do emulador, o utilitário no host pode copiar e habilitar o módulo:

```sh
.sources/toolshed/build/unix/os9/os9 copy -r build/demo-io-os9/test.os9 /tmp/work.dsk,CMDS/application
.sources/toolshed/build/unix/os9/os9 attr -q -e -pe -pr /tmp/work.dsk,CMDS/application
```

Após iniciar essa cópia, execute `application` no shell OS-9. Exemplos de arquivos precisam de um diretório atual gravável. Exemplos de vídeo exigem a configuração VDG dedicada descrita no [guia de vídeo](video.md); saída serial ou por janela não fornece, sozinha, memória VDG mapeada. Para discos HDB-DOS consulte o [guia existente](../hdbdos.md).

`COCO_GRAPHICS_ARCHIVE` deve apontar para um arquivo chamado `libcoco_graphics.a` com `coco_gfx_fill` e `coco_gfx_copy` na ABI documentada de ponteiro para pacote. O build script adiciona seu diretório à busca do linker.

Para usar a RAM alta, passe `--all-ram` com alvo `decb`; veja [orçamentos de memória e contratos do firmware](all-ram.md).
