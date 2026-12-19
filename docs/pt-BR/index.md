[Português](../pt-BR/index.md) · [English](../en/index.md)

# Bibliotecas Rust para o CoCo

Estas bibliotecas atendem programas `#![no_std]` no toolchain 6809 deste repositório. Não fornecem threads, networking ou unwinding. A disponibilidade de serviços depende do sistema e do hardware.

| Biblioteca | Responsabilidade | Dependências obrigatórias |
|---|---|---|
| `coco-runtime` | I/O, arquivos, firmware, memória, matemática e serviços OS-9 | `libm`; nenhuma biblioteca gráfica |
| `coco-graphics` | Superfícies, cores, primitivas, fontes e kernels | `core` |
| `coco-video` | Propriedade do vídeo, drivers e apresentação | runtime e graphics |
| `coco-console` | Terminal, ANSI e entrada | runtime |

O runtime e o console padrão não dependem de graphics ou video. A limpeza de código não utilizado no linker reduz bytes vinculados; desabilitar uma feature também remove a dependência da compilação. São verificações diferentes.

## Guias

- [Primeiros passos](getting-started.md): toolchain, Cargo, build, carga e execução.
- [Runtime](runtime.md): funções que não exigem gráficos.
- [Gráficos](graphics.md): modos, cores, memória, conflitos e desenho.
- [Proporção](aspect.md): coordenadas e correção 4:3.
- [Vídeo](video.md): HDB-DOS, OS-9, drivers e liberação de recursos.
- [Console](console.md): texto, ANSI, teclado, fontes e panning.
- [Programas completos](examples.md): fontes, comandos e resultados esperados.
- [Referência da API](api.md): declarações públicas, incluindo APIs condicionais.
- [Migração](migration.md): alterações da API anterior.
- [Validação](validation.md): testes, evidências, RAM e stack.

A descrição dos modos físicos não depende das páginas BASIC de 1536 bytes. Desenhar em RAM não seleciona um modo no hardware. Modos disponíveis em RAM também podem não ser apresentáveis na máquina ou no driver atual.

[Verificação registrada](results.md).

- [Perfil de execução all-RAM](all-ram.md).
- [Troca em disco e cache](swap.md).

- [Release alpha: instalação, suporte e qualificação](release.md).

- [Demonstração gráfica HDB-DOS](graphics-tour.md): nove modos, fontes legíveis, pontos quadrados e páginas fixas.

- [Círculo e quatro fontes](circle-fonts.md): PMODE 4 verde, quatro fontes juntas e círculo de raio 77.
