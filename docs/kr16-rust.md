# Port da suíte kr16 para Rust

Este port de [6809-c-benchmarks] reproduz as 12 cargas da suíte kr16 em Rust
`no_std`, com o compilador e o backend MC6809 deste repositório. Os fontes
estão em [benchmarks/kr16](../benchmarks/kr16).

| Benchmark | Carga |
| --- | --- |
| `crc16` | CRC-16/CCITT dos bytes de 0 a 255. A semente é o valor inicial do CRC. |
| `insertion_sort` | Ordenação por inserção de 64 palavras de 16 bits. |
| `mix16` | 1.024 rodadas de deslocamentos, XOR e soma de 16 bits. |
| `mul16` | 256 multiplicações de operandos variáveis, com resultado acumulado módulo 65.536. |
| `div16` | 192 divisões sem sinal com quociente e resto. |
| `copy16` | Cópia de 64 palavras por ponteiros, seguida de um deslocamento sobreposto no destino. |
| `search16` | 96 buscas binárias em 64 palavras ordenadas, alternando chaves presentes e ausentes. |
| `switch16` | 256 iterações com oito operações possíveis, escolhidas a partir do estado corrente. |
| `calls16` | 128 chamadas a uma função de três argumentos compilada à parte. |
| `gcd16` | 64 cálculos de máximo divisor comum pelo algoritmo de Euclides recursivo, compilado à parte. |
| `signed16` | 128 comparações, adições e subtrações com sinal e operandos limitados. |
| `list16` | 64 passos por uma lista encadeada de 32 nós alocados na pilha. |

Cada kernel exporta `bench_run(u16) -> u16` com a ABI C do alvo. O executável
usa a mesma rotina de teste em assembly e o mesmo layout de memória da versão
em C para LLVM. A rotina passa a semente e recebe o resultado pelo registrador
X. Os casos `calls16` e `gcd16` ligam seus auxiliares a partir de objetos
separados, sem LTO. Os dados e os acumuladores mantêm a precisão de 16 bits do
original. Índices de arrays permanecem sujeitos às verificações de limites de
Rust quando o compilador precisar emiti-las. O linker descarta seções não
referenciadas da biblioteca `core`.

## Como executar

Com o compilador local e o sysroot para ROM montados conforme o
[README](../README.md), monte o USIM da própria suíte. O exemplo usa o LWASM
instalado pelo projeto. Ajuste o caminho do executável se já tiver outro
LWASM instalado.

```sh
git clone https://github.com/DrPitre/6809-c-benchmarks.git build/6809-c-benchmarks
git -C build/6809-c-benchmarks checkout --detach 543c704dfa064e6e43d9062a7da8004849dbb236
mkdir -p build/6809-c-benchmarks/build/toolchain/bin
ln -s "$(realpath .sources/lwtools/lwasm/lwasm)" build/6809-c-benchmarks/build/toolchain/bin/lwasm
sh build/6809-c-benchmarks/tools/build-usim.sh
python3 tools/run_kr16_rust.py \
  --suite build/6809-c-benchmarks \
  --output build/kr16-rust
```

O script executa `-O0`, `-O2`, `-Os` e `-Oz`. Em cada combinação, compara os
checksums de `0`, `1`, `0x1234` e `0xffff` com a referência Python original.
Use `--case nome` ou `--optimization 2` para restringir a execução. Ambas as
opções podem ser repetidas. Escolha uma pasta de saída nova para cada rodada.

O `summary.json` registra os 192 resultados, o tamanho carregado sem a rotina
de teste e as instruções executadas dentro do intervalo medido pelo USIM.
O tamanho inclui os auxiliares efetivamente ligados, e a contagem é de
instruções, sem conversão em ciclos ou tempo. Os diretórios de cada caso
contêm assembly, LLVM IR, o programa executado, o mapa de ligação e os
comandos de compilação e execução.

[6809-c-benchmarks]: https://github.com/DrPitre/6809-c-benchmarks/tree/543c704dfa064e6e43d9062a7da8004849dbb236
