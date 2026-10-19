#!/usr/bin/env python3
"""Grava o firmware da placa-mãe da SK1 pelo cartão TF dela, sem tirar nada.

Usa a ferramenta oficial do Klipper (scripts/spi_flash/spi_flash.py), que pede
ao Klipper que já roda na placa para escrever o arquivo no cartão "M-TF" (SPI2,
CS PB12) e reiniciar no bootloader da Makerbase. O Klipper não conhece a SKIPR
Mini, então a definição é registrada aqui, sem editar o repositório do Klipper.

Uso (Klipper parado):
  sudo systemctl stop klipper
  ~/klippy-env/bin/python flash_mainboard.py out/mainboard/klipper.bin
  sudo systemctl start klipper

O nome que o bootloader procura (FIRMWARE_NAME) segue o arquivo distribuído
pela TwoTrees (mks_skipr_mini.bin); confirmar antes do primeiro uso
(docs/firmware.md).
"""
import glob
import os
import sys

KLIPPER = os.path.expanduser(os.environ.get("KLIPPER_DIR", "~/klipper"))
FIRMWARE_NAME = "mks_skipr_mini"

BOARD = {
    'mcu': "stm32f401xc",
    'spi_bus': "spi2",
    'cs_pin': "PB12",
    'firmware_path': FIRMWARE_NAME + ".bin",
    'current_firmware_path': FIRMWARE_NAME + ".CUR",
}


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    sys.path.insert(0, os.path.join(KLIPPER, "scripts", "spi_flash"))
    import board_defs
    board_defs.BOARD_DEFS["twotrees-sk1"] = BOARD
    import spi_flash
    devs = glob.glob("/dev/serial/by-id/usb-Klipper_stm32f401xc_*")
    if len(devs) != 1:
        sys.exit("Placa-mãe não encontrada (ou mais de uma): %s" % (devs,))
    sys.argv = [sys.argv[0], devs[0], "twotrees-sk1", sys.argv[1]]
    spi_flash.main()


if __name__ == "__main__":
    main()
