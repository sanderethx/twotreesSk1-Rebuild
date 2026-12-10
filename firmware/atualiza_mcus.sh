#!/bin/bash
# Atualiza o Klipper das duas placas (placa-mãe STM32 e toolhead RP2040) pelo
# Katapult, sem cartão, botões ou abrir nada. Usar depois de atualizar o Klipper
# do host (pela interface web), com a impressora PARADA. O serviço sk1-atualiza-mcus
# (sk1_atualiza_mcus.py) roda este script sozinho ou pela macro ATUALIZAR_PLACAS.
#
# Uso (na impressora, usuário mks, sem sudo):
#   bash ~/sk1/firmware/atualiza_mcus.sh
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
OUT="$HERE/out"
PY=~/klippy-env/bin/python          # o python3 do sistema não tem o pyserial
FT=~/katapult/scripts/flashtool.py
API=localhost:7125

estado=$(curl -s -m 5 "$API/printer/objects/query?print_stats=state" | grep -o '"state":"[a-z]*"' || true)
case "$estado" in *printing*|*paused*) echo "impressora em uso ($estado)"; exit 1 ;; esac

echo "==> compilando (Klipper $(git -C ~/klipper describe --tags --always --dirty))"
nice "$HERE/build_fw.sh" all

echo "==> parando o Klipper"
curl -s -X POST "$API/machine/services/stop?service=klipper" >/dev/null
# se algo falhar daqui em diante, o Klipper volta a ser ligado mesmo assim
trap 'curl -s -X POST "$API/machine/services/start?service=klipper" >/dev/null' EXIT
sleep 3

echo "==> toolhead (RP2040, /dev/ttyS0)"
$PY $FT -d /dev/ttyS0 -b 250000 -r || true      # se já estiver no Katapult, segue
sleep 2
$PY $FT -d /dev/ttyS0 -b 250000 -f "$OUT/toolhead/klipper.bin"

echo "==> placa-mãe (STM32F401, USB)"
k=$(ls /dev/serial/by-id/usb-Klipper_stm32f401xc_* 2>/dev/null || true)
[ -n "$k" ] && { $PY $FT -d "$k" -r; sleep 3; }
kat=$(ls /dev/serial/by-id/usb-katapult_stm32f401xc_* 2>/dev/null || true)
[ -n "$kat" ] || { echo "placa-mãe não entrou no Katapult"; exit 1; }
$PY $FT -d "$kat" -f "$OUT/mainboard/klipper.bin"
sleep 4

echo "==> ligando o Klipper"
curl -s -X POST "$API/machine/services/start?service=klipper" >/dev/null
sleep 15
curl -s "$API/printer/objects/query?webhooks=state&mcu=mcu_version&mcu%20MKS_THR=mcu_version"
echo
