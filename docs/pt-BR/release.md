[Português](../pt-BR/release.md) · [English](../en/release.md)

# rust-coco 0.1.0-alpha.1

Este alpha atende hosts Linux x86-64, incluindo WSL2. Inclui as quatro bibliotecas
CoCo e o compilador Rust/LLVM modificado. Uma instalação Rust comum não fornece
o alvo MC6809. As APIs podem mudar durante a série alpha.

## Instalar o SDK do compilador

Extraia `rust-coco-0.1.0-alpha.1-linux-x86_64.tar.gz` em uma pasta gravável.
Execute nela os comandos abaixo; não é necessário instalar no sistema nem usar root:

```sh
./rust-coco --version
./rust-coco install-runtime --jobs 4
./rust-coco doctor
./rust-coco build --manifest-path examples/runtime-io/Cargo.toml --target decb --release --output build/hello
```

O runtime MC6809 externo é obtido do release upstream fixado e verificado por
SHA-256. Os helpers nativos são então compilados localmente; LLVM/rustc já vêm
compilados. `--archive /caminho/mc6809.tar.xz` aceita o mesmo arquivo verificado
sem rede. O SDK contém core/alloc Rust puros, fontes, licenças e checksums, mas
não imagens ROM do runtime, discos de sistema ou emulador. Consulte os
[avisos de terceiros](../../THIRD-PARTY-NOTICES.md).

Para a implementação limitada de std:

```sh
./rust-coco prepare-std --platform decb
./rust-coco std --manifest-path examples/std-hello/Cargo.toml --release --output build/std-hello
```

Use `RUN "TEST"` no disco Disk BASIC gerado. Veja [primeiros passos](getting-started.md)
para copiar programas OS-9, requisitos de firmware/emulador e reservas de vídeo.
O arquivo de fontes usa o [bootstrap completo](../../README.md#reproduce).

## Alcance do suporte

| Área | Contrato do alpha |
|---|---|
| Alvos principais | Disk BASIC/HDB-DOS em CoCo 1/2 de 64 KiB; NitrOS-9 L1/L2 |
| Outros perfis do compilador | ROM e Tandy conforme a matriz de qualificação registrada |
| Rust | core/alloc e std parcial com recursos limitados; panic abort |
| Gráficos | Layouts físicos; apresentação OS-9 depende do driver e da máquina |
| Console | ANSI prático; bitmap pt-BR e atributos; limitações VDG nativas |
| All-RAM | Workspace do firmware preservado; IRQ/FIRQ mascaradas; swap/cache explícitos |
| Hardware | Verificação em emulador; execução física pendente |

Builds release (`--release`) são o perfil documentado para aplicações. O suporte
não equivale a std upstream completa, emulação integral VT100/xterm ou vídeo
uniforme em todo OS-9. Level 1 exclui `hypot`, `gamma` e `ln_gamma` BASIC09.

## Qualificação para manutenção

Faça commit das alterações antes de iniciar. A qualificação registra um único
commit limpo e rejeita mudanças antes da exportação. Executa a campanha completa
existente de compilador/std mais bibliotecas, all-RAM e viewers; gera os arquivos
e instala um SDK recém-extraído para recompilar/executar seus exemplos.

```sh
python3 tools/qualify_release.py --output build/release-alpha --jobs 4
```

Somente o `PASS` final e `artifacts/release-ready.json` qualificam o candidato.
`package_release.py` sozinho produz um candidato sem promoção, mesmo após CI.
Os arquivos incluem checksums e manifesto; o teste final do SDK fica registrado
ao lado deles. Publicação e push remoto são ações separadas. Preserve execuções com falha. A campanha completa pode levar várias horas. Para
retomar uma execução interrompida, repita o comando com `--resume`. O commit, os
fontes e o toolchain precisam coincidir; etapas concluídas só são reaproveitadas
após verificar seus logs e arquivos. As matrizes OS-9 também auditam cada execução
concluída. Relatórios parciais nunca qualificam um release; entradas alteradas
exigem um diretório novo.

Após corrigir apenas metadados, `--campaign build/candidato-anterior/ci`
reaudita as execuções de compilador/std contra os fontes, compilador e bytes dos
artefatos atuais. Evidências desatualizadas fazem a qualificação falhar. O novo
candidato ainda executa todos os testes de integração: API, entrada, firmware,
all-RAM, bibliotecas e SDK extraído. Os relatórios registram a origem da evidência.

O teste do SDK extraído exige `bubblewrap` (`bwrap`). A compilação ocorre com o repositório original oculto e sem rede; o arquivo verificado do runtime nativo é fornecido explicitamente. A execução em emulador usa o runner de manutenção fora desse namespace.

Os builds Cargo de debug mantêm O0 e informações de debug da aplicação, usam
`libm` otimizada e desativam geração incremental para evitar operações auxiliares
de inteiros largos ainda não suportadas. Veja [compilação de aplicações](../applications.md).
