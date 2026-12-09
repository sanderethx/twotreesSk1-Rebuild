#!/bin/bash
# Troca o bootloader da placa-mãe (STM32F401) pelo Katapult, pelo modo DFU.
# Feito UMA vez; depois o Klipper é atualizado pela USB interna (docs/firmware.md).
#
# Uso (na impressora, parada, com a base aberta):
#   sudo bash ~/sk1/firmware/dfu_mainboard.sh
#
# 1. para o Klipper; 2. pede o modo DFU (segurar BOOT0, apertar RESET, soltar BOOT0);
# 3. copia a flash inteira (bootloader de fábrica + Klipper atual) para ~/backup-mcu-*;
# 4. grava o Katapult em 0x08000000 e o Klipper em 0x08008000, conferindo cada um
#    pela leitura de volta; 5. pede um RESET e liga o Klipper.
# Se algo falhar, a placa continua em DFU (gravado de fábrica no chip): basta
# rodar de novo. Para voltar ao bootloader de fábrica: gravar boot-fabrica-32k.bin
# em 0x08000000 pelo mesmo modo DFU.
set -euo pipefail
[ "$(id -u)" -eq 0 ] || { echo "rode com sudo"; exit 1; }
FW=/home/mks/sk1/firmware/out
KAT=$FW/katapult-mainboard/katapult.bin
KLI=$FW/mainboard/klipper.bin
DEV=0483:df11
BK=/home/mks/backup-mcu-$(date +%Y%m%d-%H%M%S)

for f in $KAT $KLI; do [ -s "$f" ] || { echo "falta $f (rode build_fw.sh)"; exit 1; }; done
[ "$(stat -c %s $KAT)" -lt 32768 ] || { echo "katapult.bin maior que 32 KiB"; exit 1; }
estado=$(curl -s -m 5 "localhost:7125/printer/objects/query?print_stats=state" | grep -o '"state":"[a-z]*"' || true)
case "$estado" in *printing*|*paused*) echo "impressora em uso ($estado)"; exit 1 ;; esac

confere() {  # $1 endereço, $2 arquivo: lê de volta e compara
    local n; n=$(stat -c %s "$2"); rm -f /tmp/dfu-volta.bin
    dfu-util -a 0 -d $DEV -s "$1:$n" -U /tmp/dfu-volta.bin >/dev/null
    cmp -s "$2" /tmp/dfu-volta.bin && echo "    conferido: $(basename "$2") em $1" \
        || { echo "    DIFERENTE: $(basename "$2") em $1 (rode de novo)"; exit 1; }
}

echo "==> parando o Klipper"
systemctl stop klipper

echo
echo "Coloque o MCU em DFU: segure BOOT0, aperte e solte RESET, solte BOOT0"
echo "(botões do MCU, ao lado do H-RST). Depois tecle Enter."
read -r _
for i in $(seq 1 30); do dfu-util -l 2>/dev/null | grep -q "$DEV" && break; sleep 1; done
dfu-util -l 2>/dev/null | grep -q "$DEV" || { echo "DFU não apareceu (repita os botões e rode de novo)"; exit 1; }
echo "    STM32 em DFU"

echo "==> cópia da flash inteira (256 KiB) em $BK"
mkdir -p $BK
dfu-util -a 0 -d $DEV -s 0x08000000:262144 -U $BK/flash-completa.bin >/dev/null
head -c 32768 $BK/flash-completa.bin > $BK/boot-fabrica-32k.bin
sha256sum $BK/*.bin | tee $BK/SHA256SUMS
chown -R mks:mks $BK

echo "==> Katapult em 0x08000000"
dfu-util -a 0 -d $DEV -s 0x08000000 -D $KAT >/dev/null
confere 0x08000000 $KAT

echo "==> Klipper em 0x08008000"
dfu-util -a 0 -d $DEV -s 0x08008000 -D $KLI >/dev/null
confere 0x08008000 $KLI

echo
echo "Aperte RESET uma vez (sem o BOOT0) e tecle Enter."
read -r _
for i in $(seq 1 30); do ls /dev/serial/by-id/usb-Klipper_stm32f401xc_* >/dev/null 2>&1 && break; sleep 1; done
ls /dev/serial/by-id/ || true
systemctl start klipper
echo "==> pronto. Backup em $BK"
