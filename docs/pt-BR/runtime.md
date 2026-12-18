[Português](../pt-BR/runtime.md) · [English](../en/runtime.md)

# coco-runtime

O runtime não depende de graphics, video ou console. É possível ler arquivos, escrever texto e usar serviços do sistema sem compilar renderizadores. O crate continua dependendo de `libm`; isso não significa que todas as rotinas matemáticas sejam vinculadas ao programa.

## Módulos e contratos

| Módulo | Operações e limites |
|---|---|
| `io` | `Read`, `Write`, `read_exact`, `write_all`, `Console`, `stdin`, `stdout`, `stderr` e formatação |
| `fs` | `File`, `OpenOptions`, diretórios, leitura/escrita limitada, remoção e metadados conforme a plataforma |
| `basic` | Token `Firmware`, saída e cursor do BASIC, teclado, joystick, áudio e matemática do firmware; fora do OS-9 |
| `hardware`, `critical`, `interrupts` | Acesso direto e propriedade do hardware, regiões críticas e interrupções; fora do OS-9 |
| `device` | Sessões SCF, opções, GetStat/SetStat e rastreamento de mapeamentos OS-9; sem tipos gráficos |
| `os9`, `env`, `time` | PID, relógio, espera, ambiente, joystick e prontidão de entrada conforme o sistema |
| `process` | Saída, panic e falta de memória; sem unwinding |
| `arena`, `collections` | Heap de capacidade explícita e coleções opcionais |
| `wide`, `fp09`, `os9::basic09` | Inteiros largos, ponto flutuante e representação REAL |
| `atomic`, `sync`, `os9_signals` | Features opcionais e restrições da plataforma |

A [referência da API](api.md) inclui assinaturas, argumentos, tipos de retorno e contratos nas fontes, inclusive APIs condicionais. Os [serviços existentes](../services.md) detalham o filesystem e o alocador.

## Entrada e saída

`read` pode retornar menos bytes que o solicitado; zero representa EOF. `read_exact` retorna `UnexpectedEof` se faltar entrada. `write_all` repete escritas parciais e retorna `WriteZero` quando não há progresso. Os buffers pertencem ao chamador e as operações básicas não alocam.

Escrita de arquivos é binária. As saídas textuais traduzem LF para CR quando exigido pelo firmware/OS-9. No OS-9, os caminhos herdados 0/1/2 preservam redirecionamento; no BASIC, stderr compartilha a tela. `io::Console` é I/O simples, diferente de `coco_console::Terminal`.

Erros incluem `Closed`, `Unsupported`, `InvalidInput`, `UnexpectedEof`, `WriteZero`, `OutOfMemory`, `TooLarge` e `Os(código)`. Use `close()` explícito quando for necessário observar falhas de encerramento; drop apenas tenta liberar os recursos.

## Hardware e memória

Tokens de firmware/hardware têm construtores `unsafe`: o chamador deve garantir exclusividade e estado compatível da máquina. Não acesse os registradores diretamente numa aplicação OS-9. Callbacks de interrupção obedecem ao contrato documentado e não devem introduzir alocação ou reentrada indevida no firmware.

`alloc` habilita coleções upstream e exige um alocador configurado pela aplicação. A macro de runtime instala os handlers indicados no guia existente; não instale dois alocadores ou dois panic handlers. `HashMap`, atomics e `Arc` têm features próprias. Heap reservado, memória usada e stack são grandezas distintas.

## Sessões OS-9 de baixo nível

`device::Session::new(file, raw_input)` possui o arquivo e salva as opções SCF. A entrada raw desabilita processamento de terminal para ler bytes; `close` explícito restaura opções e fecha o arquivo, e drop tenta a mesma liberação. `Session::read` usa o I/O nativo do runtime sem envolver renderizador de terminal.

`Mappings::new(level)` captura a DAT do processo no Level 2. Chame `record()` imediatamente após um serviço de driver que possa criar mapeamentos, inclusive quando esse serviço retornar erro; `release()` libera somente os mapeamentos novos sob sua responsabilidade. Um `Mappings` avulso exige `release()` explícito; os guards de vídeo/texto organizam essa liberação. Mantenha propriedade exclusiva durante o rastreamento e nunca libere um mapeamento enquanto uma superfície o empresta.

`stat`, `word`, `output` e `status` expõem pacotes nativos e tradução de erros. Não validam se um caminho arbitrário corresponde a um driver VDG. Os guards de vídeo/texto fornecem esse fluxo; seus construtores unsafe exigem dispositivo compatível e exclusivo. O glue nativo mantém os nomes históricos `coco_console_os9_*` para linkedição, sem dependência Rust de `coco-console`.

## Matemática

O REAL do BASIC09 e o float de cinco bytes do Color BASIC são formatos distintos. Conversões e operações retornam erros de domínio, faixa ou representação. `hypot`, `gamma` e `ln_gamma` ficam fora do suporte Level 1; os experimentos compactos não foram adotados. Veja [contratos do REAL BASIC09 na fonte](../../crates/coco-runtime/src/os9/basic09.rs).

## Exemplos completos

- [Saída textual](../../examples/runtime-io/src/lib.rs).
- [Criar e reler um arquivo](../../examples/runtime-files/src/lib.rs).
- [Entrada bloqueante e não bloqueante](../../examples/runtime-input/src/lib.rs).
- [Firmware, joystick e áudio](../../examples/firmware/src/lib.rs).
- [Coleções e alocação](../../examples/standard/src/lib.rs).
- [Atomics](../../examples/atomics/src/lib.rs).

Os programas de teclado aguardam uma tecla. Arquivos e relógio podem ser indisponíveis em cartucho; isso é reportado como erro, não simulado silenciosamente.

A feature `swap` adiciona [salvamento/restauração de buffers e armazenamento paginado em disco](swap.md). O [perfil all-RAM](all-ram.md) preserva a área do firmware e mapeia ROM temporariamente para chamadas de serviço.
