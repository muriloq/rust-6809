[Português](../pt-BR/validation.md) · [English](../en/validation.md)

# Validação e diagnóstico

Os testes distinguem execução aprovada, build aprovado sem execução, configuração indisponível e falha. Nunca interprete `NOT_RUN` como teste executado. Resultados detalhados preservam fontes, artefatos e perfis usados.

```sh
python3 tools/test_console.py --output build/console-check --jobs 3
python3 tools/test_library_examples.py --output build/library-example-builds --jobs 3
python3 tools/execute_library_examples.py --builds build/library-example-builds --output build/library-example-runs --os9-boot build/console-check/media/l2/boot.dsk
python3 tools/smoke.py --manifest tests/graphics.json --group graphics --target decb --opt 2 --results-dir build/graphics-decb
python3 tools/smoke.py --manifest tests/graphics.json --group graphics --target os9 --os9-profile nitros9-l1 --os9-profile nitros9-l2 --opt 2 --results-dir build/graphics-os9
python3 tools/check_library_docs.py
```

Use diretórios de saída novos. O teste de console inclui host, envelope DECB, HDB-DOS IDE, cinco perfis OS-9, teclas reais, guardas de propriedade e discos privados de drivers. O runner de exemplos compila programas completos; o executor de produtos registra as execuções separadamente.

No host, configure `CARGO_HOME` para `.tools/cargo`, `RUSTC` para `.tools/bootstrap/bin/rustc` e `RUSTDOC` para `.tools/bootstrap/bin/rustdoc`. Use caminhos absolutos nos valores dessas variáveis. Para o alvo, o wrapper escolhe o compilador 6809. Gere a referência HTML pelo comando do construtor de documentação.

A suíte gráfica verifica empacotamento independente, nove geometrias, fases VDG, atributos compartilhados, rejeição sem alteração, sobreposição, recorte, fontes e proporção. A suíte de terminal preserva os testes de ANSI e entrada. Probes de compilação rejeitam empréstimos que escapam e leitores concorrentes do firmware.

Tamanho do módulo, `.bss`, framebuffer, canvas, fonte editável e stack devem ser contabilizados separadamente. O canvas custa três bytes por célula; não é obrigatório. Uma reserva de stack não é uma medição de pico. Priorize bytes vinculados e informe quais perfis realmente executaram.

## Problemas comuns

| Sintoma | Verificação |
|---|---|
| Linker informa RAM acima de `$8000` | Use renderer tipado, release/size+LTO e buffers reservados; mantenha o limite |
| Fonte/layout inválido | Verifique colunas, zoom corrigido e dimensões inteiras de célula |
| `NonCanonical` | Memória raw/alfanumérica não é um bitmap SG canônico |
| `ColorConflict` | Use operação de grupo/par ou escolha explicitamente outra política |
| Driver não suporta modo | Verifique máquina, nível e acompanhante compatível |
| PMODE no OS-9 L2 sem memória | Verifique espaço lógico para o mapeamento, não só RAM física |
| Teclado parece consumir uma tecla | Use o retorno da leitura não bloqueante antes de bloquear |
| Erro 207 antes da aplicação | O processo ou seu startup não encontrou memória; não é um resultado numérico |

Os exemplos interativos exigem eventos reais de teclado para terminar. O viewer usa setas ou H/L e Q; cada teste registra a saída para BASIC ou o status nativo OS-9.

O executor preserva as entradas empacotadas. No DECB verifica o registrador de retorno, pilha, página direta e o marcador original de conclusão do BASIC; no OS-9 usa um supervisor independente com F$Fork/F$Wait. No exemplo interativo de entrada `/term` no OS-9, um marcador no supervisor independente sinaliza o sucesso de F$Fork; então o emulador pressiona uma tecla real. O programa filho permanece inalterado; redirecionamento de stdin não é usado como estímulo de teclado. A qualificação separada do console também testa pressionamento e liberação nos cinco perfis OS-9.

O redesenho completo do viewer bitmap pode exceder a espera padrão de dez segundos do depurador. Seu teste permite sessenta segundos por parada e verifica os pixels resultantes e as teclas reais H/L/Q. Esse prazo é um orçamento de teste, não uma garantia de desempenho.

## Medições opcionais de memória

```sh
python3 tools/setup_stack_profiler.py
python3 tools/report_console_layout.py --artifacts build/console-check --output build/console-layout
python3 tools/profile_console_stack.py --artifacts build/console-check --output build/console-stack
```

Os tamanhos vêm de constantes no LLVM IR do alvo, não de ponteiros do host. O observador calibrado mede cada chamada `rust_entry` listada até seu retorno, incluindo chamadas internas e interrupções. Exclui CRT/BASIC fora desse intervalo e não estabelece um limite para qualquer aplicação.

## Fontes pt-BR e 42 colunas

O caso nativo verifica pixels, edição de glifo, cursor, atributos e a última coluna em 40/42 colunas. Para o viewer, repita o build com `pmode4`, `columns40`, `columns42` e `columns51`, ajustando `--columns`. `--bitmap` distingue PMODE 4 de 32 colunas do console VDG nativo; `--check-text` verifica pixels de minúsculas, acentos e atributos antes e depois do panning.

```sh
python3 tools/smoke.py --manifest tests/console.json --case console_ptbr_pmode4 --target decb --opt 2 --results-dir build/ptbr-pixels-decb
python3 tools/smoke.py --manifest tests/console.json --case console_ptbr_pmode4 --target os9 --os9-profile nitros9-l1 --os9-profile nitros9-l2 --opt 2 --results-dir build/ptbr-pixels-os9
python3 tools/cargo_coco.py --manifest-path examples/console-demo/Cargo.toml --target decb --release --console-buffer --features columns42 --output build/viewer42
python3 tools/test_console_example.py --package build/viewer42 --output build/viewer42-check --columns 42 --bitmap --check-text
```

## Viewer completo no OS-9 L2

O teste usa um disco privado com driver VDG e executa o módulo empacotado sem modificações. Consulta o endereço retornado por `SS.DStat`, verifica pixels pt-BR/atributos antes e depois do panning com teclas reais e exige saída zero por `F$Fork`/`F$Wait`. A entrada padrão é `/term`: herdar o arquivo `startup` impede que o driver selecione corretamente a janela ativa. O depurador distingue os mesmos endereços lógicos nas tarefas de kernel e usuário. Aumentamos apenas o tempo simulado disponível para desenho.

O teste separado da ponte injeta resultados no retorno de `I$Write` e verifica erro com B=0, escrita incompleta e preservação de um erro válido. Essa injeção é exclusiva desse teste negativo; a execução positiva usa apenas observação e teclas físicas emuladas.

```sh
python3 tools/cargo_coco.py --manifest-path examples/console-demo/Cargo.toml --target os9 --release --features columns42,os9-level2 --output build/viewer42-os9
python3 tools/test_console_os9_example.py --package build/viewer42-os9 --output build/viewer42-os9-run --os9-boot build/console-check/media/l2/boot.dsk --columns 42
python3 tools/test_console_os9_example.py --package build/viewer42-os9 --output build/viewer42-os9-errors --os9-boot build/console-check/media/l2/boot.dsk --bridge-errors-only
```
