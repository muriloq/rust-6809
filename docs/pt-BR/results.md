[Português](../pt-BR/results.md) · [English](../en/results.md)

# Verificação registrada

Estes resultados descrevem a campanha em emuladores preservada em `build/`. Execute a validação novamente ao alterar fontes. Não são certificação em hardware físico.

| Verificação | Resultado |
|---|---|
| Python | PASS: 283 |
| Runtime / todas as features | PASS: 29 |
| Console / fontes | PASS: 26 |
| Console / padrão | PASS: 19 |
| Gráficos / embedded-graphics | PASS: 10 |
| Rustdoc / execução + rejeição de compilação | PASS: 3 + 1 |
| Console / configurações + execuções | PASS: 80 + 147 |
| Kernels ASM / configurações + execuções | PASS: 3 + 6 |
| Exemplos Rust / builds + execuções | PASS: 19 + 19 |
| Viewers / 32, 40, 51 colunas | PASS: 3 |

A matriz cobre Disk BASIC, HDB-DOS IDE e cinco perfis OS-9: NitrOS-9 Level 1/2, Tandy Level 2, Level 2 beta e windowing. Renderizadores bitmap/SG também são testados em RAM; esses resultados não significam suporte de apresentação SG estendido no CoCo 3. Testes dedicados de apresentação usam boots VDG NitrOS-9 privados: texto nativo e os nove modos físicos no Level 1; texto nativo, SG4 e PMODE 0–4 no Level 2.

Os 11 programas completos dos guias produziram 19 builds e 19 execuções verificadas. A entrada usa eventos reais do teclado emulado; retornos OS-9 vêm do supervisor independente. Os viewers verificam panning nos dois sentidos, pixels, preservação do launcher e retorno ao BASIC.

## Memória

O IR do alvo informa `Cell=3`, `Style=2`, `Font=8` e `Keyboard<NoInput>=14` bytes no alvo de 16 bits. Buffers de pixels, canvas retido e dados de fontes editáveis são memória adicional do chamador.

| Caso observado | Pico de pilha em bytes |
|---|---:|
| `console_terminal` | 530 |
| `console_framebuffer` | 30 |
| `console_hdb_display` | 47 |
| `console_bitmap_pmode4` | 245 |
| `console_bitmap_sg24` | 243 |

Essas observações calibradas cobrem somente os vetores `rust_entry` listados e suas chamadas internas/interrupções. Excluem CRT/BASIC fora desse intervalo e não são limites do programa inteiro.

Evidências: `build/coco-library-validation.json`, `build/coco-split-release/summary.json`, `build/coco-library-executions-verified/summary.json`, `build/coco-layout-release/layout.json` e `build/coco-stack-release/summary.json`. Relatórios preservam hashes de fontes/dependências e artefatos; a auditoria consolidada rejeita dependências do console alteradas.

[Reproduzir](validation.md).

## All-RAM / swap

O incremento all-RAM posterior passou em 286 testes Python, 29 testes do runtime, cinco testes de falhas/repetição do cache e um teste de rejeição de empréstimo pelo compilador. Dez configurações em emulador cobrem Disk BASIC/HDB-DOS, caches de 6/8 KiB, arquivos de 40/96 KiB e o viewer de 51 colunas. O código alto executa acima de `$8000` nesses builds; cada byte persistido é verificado independentemente. Dois casos std e o controle negativo de saída ausente passaram no HDB-DOS; um produto Cargo/std retornou ao BASIC.

[Evidências compactas](../../tests/results/all-ram-swap-2026-12-18.json). [Perfil all-RAM](all-ram.md) e [API de armazenamento](swap.md).

## Fontes pt-BR, atributos e PMODE 4 de 42 colunas

O incremento passou em 28 testes do console com fontes, 20 sem gráficos, 12 de graphics com fontes/embedded-graphics e 286 testes Python, além dos doctests e da documentação bilíngue. Os testes com oráculo de pixels cobrem os renderizadores tipado e dinâmico nos PMODEs 0–4 e SG8/12/24, incluindo normal/negrito/sublinhado/ambos, recorte e proteção de memória. O caso nativo passou oito vetores em quatro configurações: Disk BASIC, HDB-DOS e NitrOS-9 L1/L2. Os oito viewers completos (32/40/42/51 colunas × Disk BASIC/HDB-DOS) passaram com teclas reais, panning, pixels pt-BR e retorno ao BASIC; 42 colunas também passou em all-RAM.

Falha inicial, posteriormente corrigida: o viewer completo de 42 colunas no NitrOS-9 L2 compilou, mas retornou `E$NotRdy` (246) em `SS.DStat` durante a abertura da tela gráfica, antes da renderização. Os testes de pixels L1/L2 usam superfícies em memória e não qualificam essa abertura. O diagnóstico foi feito em uma cópia temporária do exemplo; o resultado com falha foi preservado. Hardware físico não foi testado.

[JSON](../../tests/results/console-ptbr-42-2026-12-18.json).

## Correção do viewer OS-9 L2

A causa foi `E$NoRAM` (237) em `F$MapBlk`, ocultado por uma restauração de D no driver. Inicializar gráficos antes do caminho SCF do teclado resolveu a alocação. A ponte agora rejeita carry de erro com B=0. O viewer completo de 42 colunas passou no OS-9 L2 com verificação independente de pixels pt-BR/atributos, teclas L/H/Q, panning e saída zero. Os testes de apresentação passaram sete vetores em cada nível (L1/L2); três testes de falha da ponte passaram e o controle com a ponte antiga foi corretamente rejeitado. Os 286 testes Python passaram. O módulo cresceu de 22.991 para 23.033 bytes; a reserva de dados/pilha permanece 7.128 bytes.

[JSON](../../tests/results/os9-viewer-fix-2026-12-18.json).
