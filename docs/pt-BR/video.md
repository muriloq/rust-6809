[Português](../pt-BR/video.md) · [English](../en/video.md)

# coco-video

A biblioteca apresenta memória e configura dispositivos. Não implementa algoritmos de desenho. `MemoryBuffer` é apenas RAM, sem acesso ao hardware. `VideoMemory` empresta slices vinculados à vida do proprietário. `surface<M>` verifica o modo e importa bytes canônicos; `clear_surface<M>` inicializa um novo bitmap no guard.

`DisplayConfig` contém `ColorSet::{Primary,Alternate}`. `set_color_set` troca o conjunto quando suportado; não é uma paleta RGB. Erros incluem estado fechado, modo não suportado, buffer/endereço inválido e falhas do OS-9.

## HDB-DOS / Disk BASIC

`HdbDisplay::claim(mode, memory, previous, machine, config)` seleciona um buffer reservado. `present(surface, ...)` apresenta uma superfície já desenhada. Ambos são `unsafe`: o chamador deve possuir o vídeo exclusivamente, fornecer o estado anterior real e reservar RAM válida fora do programa, pilhas e áreas do BASIC.

O endereço deve estar alinhado a 512 bytes, começar a partir de `$0400` e terminar até `$8000` no contrato atual. O SAM tem registradores de seleção que não podem ser lidos para reconstruir automaticamente o estado antigo. `VideoState::BASIC` descreve texto em `$0400`.

CoCo 1/2 apresenta os nove modos. CoCo 3 deve estar previamente em compatibilidade; SG8/12/24 retornam `Unsupported`. Não faça saída de texto pelo firmware enquanto um modo gráfico estiver ativo. `close` restaura o modo/configuração, mas não uma cópia dos pixels antigos. Drop tenta fechar; use `close()` para observar erros.

## OS-9 / NitrOS-9

`Os9Display::open(file, mode, level, config)` é `unsafe` porque exige posse exclusiva de um console VDG, estado inicial alfanumérico e ausência de alocação gráfica anterior. O nível do kernel é explícito. Use um caminho dedicado, não assuma que stdout é um dispositivo VDG.

A biblioteca usa `SS.AlfaS`, `SS.DStat`, opções de caminho e os serviços de alocação do driver. Não escreve SAM/PIA diretamente na aplicação. Mapeamentos Level 2 criados pela sessão são rastreados e liberados; mapeamentos anteriores são preservados. Slices retornados pelo guard não podem sobreviver a ele.

| Configuração | Exibição |
|---|---|
| Driver VDG existente | Texto, SG4 e PMODE 3/4 conforme os serviços disponíveis |
| CoCo 1/2 + acompanhante Level 1 | PMODE 0–4 e SG4/8/12/24 |
| CoCo 3 + acompanhante Level 2 | PMODE 0–4 e SG4; sem SG estendido |
| Janela/serial sem mapeamento VDG | Erro explícito; I/O simples do runtime continua disponível |

O driver existente aloca 6144 bytes mesmo para modos menores; Level 2 pode precisar de um bloco lógico de 8 KiB. O tamanho de `Surface<M>` não promete uma alocação menor no driver. Uma configuração de janelas pode esgotar o espaço lógico de mapeamento apesar de haver RAM física livre; os testes usam uma configuração VDG dedicada.

## Acompanhante opcional

```sh
python3 tools/build_console_driver.py --output build/video-driver-l1
python3 tools/console_media.py --profile nitros9-l1 --output build/video-test-l1
python3 tools/console_media.py --profile nitros9-l2 --output build/video-test-l2
```

As ferramentas geram cópias privadas e preservam fontes e discos originais. Não instalam drivers no sistema. Use os módulos gerados somente num boot compatível, mantendo backup do disco original.

A ABI privada é sondada por GetStat `$CC`: X=`$4354`, Y=2. SetStat recebe X=2/4/6 para SG8/12/24 ou `$B003/$C004/$D005` para PMODE 0/1/2, com CSS no bit 3 do byte alto. A memória gráfica deve ser alocada primeiro pelo driver. O acompanhante exige console exclusivo e não oferece troca entre terminais durante o uso.

Veja [HDB-DOS](../../examples/video-hdb/src/lib.rs), [OS-9](../../examples/video-os9/src/lib.rs) e a [referência](api.md). O exemplo OS-9 termina o empréstimo da superfície antes de fechar o guard.

## Inicialização do viewer no OS-9 L2

Inicialize o vídeo com `Os9Display::open` antes de abrir o segundo caminho SCF usado pelo teclado. O driver precisa mapear um bloco inteiro de 8 KiB no espaço lógico do processo do sistema; a alocação antecipada do buffer do segundo caminho pode impedir esse mapeamento, mesmo com RAM física livre. O viewer mantém caminhos separados e restaura as opções de cada um ao fechar.

Algumas versões de CoVDG perdem o código de erro de `F$MapBlk`: mantêm carry de erro, mas retornam B=0. A ponte agora converte esse caso em `E$Write` (245), preservando códigos válidos. Assim, uma falha de ativação não aparece como sucesso seguido de `E$NotRdy` na consulta seguinte.
