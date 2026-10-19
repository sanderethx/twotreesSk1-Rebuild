# TwoTrees SK1 — sistema modernizado

Tudo o que é preciso para reinstalar e manter a SK1 com Armbian (Debian 13),
Klipper, Moonraker e Mainsail atuais, mantendo a tela original.

| Pasta | Conteúdo |
|---|---|
| `klipper/extras/twotrees_compat.py` | Compatibilidade com a tela, **sem editar o Klipper** (substitui o patch de fábrica) |
| `firmware/` | Configs versionadas dos firmwares e `build_fw.sh` |
| `mksclient/` | Tela: binário original + bibliotecas antigas isoladas + serviço |
| `config/` | `printer.cfg` dividido por assunto |
| `scripts/` | Instalação e ajustes do sistema |
| `docs/` | Procedimentos (gravação de firmware, recuperação) |

## Decisões principais

- **Sistema:** Armbian oficial `mkspi`, Debian 13 trixie mínimo, kernel 6.18,
  com overlay `rockchip-rk3328-uart1` (`ttyS1` = tela). `ttyS0` = toolhead.
- **Klipper/Moonraker/Mainsail:** upstream, sem modificações. O Moonraker de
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
