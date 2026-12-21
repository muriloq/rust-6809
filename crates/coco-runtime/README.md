# coco-runtime

[Português](../../docs/pt-BR/index.md) · [English](../../docs/en/index.md)

PT: Biblioteca `no_std` para o Tandy Color Computer. Consulte os guias bilíngues para contratos, configuração, limitações por plataforma e programas Rust completos.

EN: A `no_std` library for the Tandy Color Computer. See the bilingual guides for contracts, configuration, platform limitations and complete Rust programs.

- [Referência / API](../../docs/en/api.md)
- [Exemplos / Examples](../../docs/en/examples.md)
- [Validação / Validation](../../docs/en/validation.md)

## Teclado, áudio e VDG / Keyboard, audio and VDG

PT: `Hardware::keyboard_matrix()` deixa as colunas inativas em alta
impedância durante a leitura. As guardas retornadas por `Hardware::audio()` e
`Firmware::audio()` restauram as configurações da PIA usadas pelo DAC ao sair do
escopo. No OS-9, use `device::Session` para modo e cursor VDG e
`device::Mappings::acquire_screen()` para rastrear as alocações DAT do driver.

EN: `Hardware::keyboard_matrix()` leaves inactive columns in a high-impedance
state during the scan. The guards returned by `Hardware::audio()` and
`Firmware::audio()` restore the PIA configuration used by the DAC when they go
out of scope. On OS-9, use `device::Session` for VDG mode and cursor requests and
`device::Mappings::acquire_screen()` to track the driver's DAT allocations.

The CoCo 1/2 DAC routines in `asm/audio` can be assembled with an application.
`music_ebdt.inc` consumes a generated `music_score.inc` and supports the
EBDT score and PCM percussion in the Wobblemode raster. `pcm4_wobble.asm`
plays packed 4-bit speech before a Disk BASIC program loads its main binary.
The launcher supplies the SG24 caption pixels and PCM data. The Goblin build
provides examples of both players and publishes their input data separately.
