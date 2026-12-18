[Português](../pt-BR/swap.md) · [English](../en/swap.md)

# Armazenamento em disco

Habilite a feature `swap` de `coco-runtime`. Ela não depende de gráficos nem aloca heap. `SwapFile` usa o filesystem do runtime; `PageCache` também aceita implementações próprias de `BackingStore`.

O armazenamento é explícito. Salvar um buffer permite reutilizar sua RAM; não desaloca o buffer nem move objetos Rust comuns. Offsets e números de página são identificadores u32, não ponteiros dereferenciáveis. Codifique dados explicitamente em vez de salvar ponteiros ou cabeçalhos de coleções.

## Salvar e restaurar buffers inteiros

```rust
use coco_runtime::swap::SwapFile;
fn checkpoint() -> Result<(), coco_runtime::io::Error> {
    let mut swap = SwapFile::create_new("DATA.SWP", 32768)?;
    let mut work = [0x5a; 1024];
    swap.save(0, &work)?;
    work.fill(0); // A RAM pode ser reutilizada por outra tarefa.
    swap.restore(0, &mut work)?;
    assert_eq!(work, [0x5a; 1024]);
    swap.close()
}
```

`create_new` recusa nomes existentes e inicializa com zeros todo o arquivo de tamanho fixo. Disco cheio e erros de I/O são propagados; uma criação incompleta pode deixar um arquivo parcial para remoção pelo chamador. `open` reabre sem truncar. `len` informa o tamanho. `save`/`restore` transferem o slice inteiro no offset em bytes; ultrapassar o fim retorna `InvalidInput`. EOF prematuro retorna `UnexpectedEof`. O arquivo deve ficar sob uso exclusivo desse proprietário.

Chame `flush` para confirmar escritas sob o contrato do filesystem. `close` tenta flush e fechamento e retorna o primeiro erro. Arquivos não são removidos automaticamente. Não há transação, journal ou atomicidade adicional contra perda de energia. No OS-9, flush do runtime não equivale a sincronização do disco; a nova implementação em arquivo está qualificada por execução no Disk BASIC/HDB-DOS.

## Cache de páginas limitado

```rust
use coco_runtime::swap::{SwapFile, PageCache, CacheSlot};
fn cached() -> Result<(), coco_runtime::io::Error> {
    let mut swap = SwapFile::open("DATA.SWP")?;
    let mut ram = [0; 8192];
    let mut slots = [CacheSlot::EMPTY; 32];
    {
        let mut cache = PageCache::<_, 256>::new(&mut swap, &mut ram, &mut slots)?;
        cache.page_mut(100)?[7] = 42;
        assert_eq!(cache.page(100)?[7], 42);
        cache.flush()?;
    }
    swap.close()
}
```

Para cache de dados de 6 KiB use `ram=[0;6144]` e 24 posições. Com páginas de 256 bytes, 8 KiB usam 32 posições. Metadados são adicionais: o alvo atual de 16 bits usa seis bytes por posição, ou 144/192 bytes nessas configurações, além do cabeçalho do cache. Consulte `size_of` em outro compilador/alvo. Os programas completos mantêm arrays grandes na BSS para poupar a pilha.

A substituição é FIFO. Um acerto reutiliza a página residente; uma falta carrega a página inteira. Páginas sujas são escritas antes da substituição. Um slice emprestado de `page` ou `page_mut` impede outra chamada de expulsar aquela página enquanto estiver em uso. O tamanho da página é um parâmetro constante de 1 a 32767 bytes; o arquivo deve ter tamanho positivo e múltiplo da página, e RAM/metadados devem ter quantidades compatíveis. Página inválida retorna `InvalidInput`.

`page_mut` marca a página como suja. `flush` escreve as páginas sujas e confirma o armazenamento. `invalidate` confirma e esvazia o cache. **Faça flush antes de descartar o cache: seu drop não executa I/O.** Para acessar buffers inteiros, confirme e libere o empréstimo do cache e use `SwapFile` diretamente. Reconstrua o cache depois, evitando páginas obsoletas. Falha na escrita mantém a página suja para repetir; leitura parcial/com erro invalida a posição, sem expor dados corrompidos como leitura bem-sucedida.

O filesystem limita a capacidade virtual. Um volume lógico RS-DOS divide seus grânulos livres entre executável e arquivos de troca; um IDE maior não transforma um único arquivo em armazenamento ilimitado. A camada nativa atual limita arquivos a 156672 bytes; o espaço disponível costuma ser menor. Escolha um tamanho que caiba no volume. Não há worker assíncrono de disco, compressão, troca transparente do heap ou paginação automática do espaço de endereços Rust.

## Programa completo e testes

O [exemplo all-RAM](../../examples/all-ram/src/lib.rs) cria 40 KiB, edita 32 KiB pelo cache, salva/restaura o buffer RAM inteiro nos 8 KiB restantes, fecha/reabre e retorna ao BASIC. Compile com `--all-ram`; use `--features cache6` para a variante de 6 KiB. Veja [comandos de execução](all-ram.md).

```sh
CARGO_HOME="$PWD/.tools/cargo" RUSTC="$PWD/.tools/bootstrap/bin/rustc" RUSTDOC="$PWD/.tools/bootstrap/bin/rustdoc" .tools/bootstrap/bin/cargo test --offline --manifest-path crates/coco-runtime/Cargo.toml --features swap
python3 tools/test_all_ram.py --output build/all-ram-check
```

Testes no host cobrem substituição, recuperação de falhas de escrita/leitura/flush e limites. Um doctest de falha de compilação rejeita manter uma referência de página durante outro acesso mutável ao cache. Os testes em emulador comparam cada byte persistido independentemente da releitura pelo programa.

A feature `large-swap` do exemplo aumenta o arquivo para 96 KiB (88 KiB de dados paginados mais 8 KiB para checkpoint), acima da RAM física. Pode ser combinada com `cache6`.

```sh
python3 tools/cargo_coco.py --manifest-path examples/all-ram/Cargo.toml --target decb --all-ram --release --features large-swap --output build/all-ram-large
```
