# TwoTrees SK1 — sistema modernizado

Tudo o que é preciso para reinstalar e manter a SK1 com Armbian (Debian 13),
Klipper e Moonraker atuais, a Voyager UI como interface web e uma tela própria e aberta (sk1-tela).
Só componentes nativos do Klipper/Moonraker ou de código aberto: nada fechado
de fábrica e nenhuma extensão do Klipper fora do repositório oficial.

| Pasta | Conteúdo |
|---|---|
| `firmware/` | Configs versionadas dos firmwares e `build_fw.sh` |
| `tela/` | Tela nova: gerador das imagens (`assets.py`), projeto do editor, `sk1-tela.tft` e o cliente `cliente/sk1tela.py` (serviço `sk1-tela`) |
| `config/` | `printer.cfg` dividido por assunto + `moonraker.conf` |
| `system/` | Overlay da placa (tela, Wi-Fi AP6212, SPI), firmware do Wi-Fi, serviço de Wi-Fi do primeiro boot |
| `scripts/` | `build_image.py` (imagem do cartão), `install.sh`, `harden.sh`, `voyager-ui.sh` + nginx da Voyager UI |
| `keys/` | `authorized_keys` (fora do git, crie a partir do `.exemplo`): suas chaves públicas SSH para o usuário `mks` |
| `retomada/` | Serviço `sk1-retomada`: continua a impressão depois de queda de energia ou erro (`docs/retomada.md`) |
| `tests/` | Klipper em modo simulação com a configuração e as macros; teste do gerador da retomada |
| `docs/` | `instalacao.md`, `firmware.md`, `toolhead.md`, `retomada.md` |

Começar por `docs/instalacao.md`.

## Decisões principais

- **Sistema:** Armbian oficial `mkspi`, Debian 13 trixie mínimo, kernel 6.18,
  com os overlays `rk3328-mkspi-disable-lcd-spi` (`ttyS1` = tela) e `sk1` (Wi-Fi, SPI). `ttyS0` = toolhead.
- **Klipper/Moonraker:** upstream, sem modificações. Moonraker na última versão estável; interface web: Voyager UI (versão fixa conferida pelo SHA-256, porta 80; o Mainsail foi retirado); o Klipper segue o `master` (a v0.13.0 não instala no Python 3.13 do Debian 13). O Moonraker de
  fábrica tinha patches (`gimage`/`simage`, cópia do pendrive), mas a tela não os usa.
- **Placa-mãe** (STM32F401, cristal 8 MHz, bootloader de 32 KiB, USB): ver
  `firmware/mainboard-stm32f401.config`.
- **Toolhead** (T1 THR V1.0, RP2040, UART0 250000): Katapult + Klipper, flash
  `GENERIC_03H` com CLKDIV 4 (evita travamento no boot).
- **Tela** (TJC 480x272 em `ttyS1`): `sk1-tela`, programa aberto em Python
  (Moonraker pelo socket unix, tela pela serial com imagens + xstr/xpic). O
  `mksclient` de fábrica (fechado) foi retirado.
- **Diagnóstico de vibração:** só o nativo do Klipper (`SHAPER_CALIBRATE`,
  `TEST_RESONANCES` e `~/klipper/scripts/graph_accelerometer.py`). O Shake&Tune
  foi retirado: o teste de correias dele derrubava a placa ("Timer too close").
