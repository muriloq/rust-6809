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
