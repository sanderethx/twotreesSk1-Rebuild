# TwoTrees SK1 — sistema modernizado

Tudo o que é preciso para reinstalar e manter a SK1 com Armbian (Debian 13),
Klipper, Moonraker e Mainsail atuais, mantendo a tela original.

| Pasta | Conteúdo |
|---|---|
| `klipper/extras/twotrees_compat.py` | Compatibilidade com a tela, **sem editar o Klipper** (substitui o patch de fábrica) |
| `firmware/` | Configs versionadas dos firmwares e `build_fw.sh` |
| `mksclient/` | Tela: binário original + bibliotecas antigas isoladas + serviço |
| `config/` | `printer.cfg` dividido por assunto + `moonraker.conf` |
| `system/` | Overlay da placa (tela, Wi-Fi AP6212, SPI), firmware do Wi-Fi, serviço de Wi-Fi do primeiro boot |
| `scripts/` | `build_image.py` (imagem do cartão), `install.sh`, `harden.sh`, nginx do Mainsail |
| `keys/` | Chave pública SSH autorizada no usuário `mks` |
| `tests/` | Klipper em modo simulação com a configuração e o módulo |
| `docs/` | `instalacao.md`, `firmware.md`, `toolhead.md` |

Começar por `docs/instalacao.md`.

## Decisões principais

- **Sistema:** Armbian oficial `mkspi`, Debian 13 trixie mínimo, kernel 6.18,
  com os overlays `rk3328-mkspi-disable-lcd-spi` (`ttyS1` = tela) e `sk1` (Wi-Fi, SPI). `ttyS0` = toolhead.
- **Klipper/Moonraker/Mainsail:** upstream, sem modificações. Moonraker e Mainsail na última versão estável; o Klipper segue o `master` (a v0.13.0 não instala no Python 3.13 do Debian 13). O Moonraker de
  fábrica tinha patches (`gimage`/`simage`, cópia do pendrive), mas a tela não os usa.
- **Placa-mãe** (STM32F401, cristal 8 MHz, bootloader de 32 KiB, USB): ver
  `firmware/mainboard-stm32f401.config`.
- **Toolhead** (T1 THR V1.0, RP2040, UART0 250000): Katapult + Klipper, flash
  `GENERIC_03H` com CLKDIV 4 (evita travamento no boot).
- **Tela** (TJC 480x272 em `ttyS1`, 115200): `mksclient` original. Usa só 9
  métodos estáveis do Moonraker; `/usr`, `/etc` e `/boot` ficam somente leitura
  para ele (bloqueia instalação de `.deb` pelo pendrive).

Análises que levaram a essas decisões: `../ANALISE_INICIAL.md`,
`../ANALISE_MKSCLIENT.md`, `../LEVANTAMENTO_IMPRESSORA.md`.
