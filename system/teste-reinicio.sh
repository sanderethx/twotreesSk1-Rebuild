#!/bin/bash
# Testa se a placa volta sozinha de um travamento do kernel (SK1).
#
# Força um pânico do kernel (sysrq "c"); com kernel.panic = 10 a placa deve
# reiniciar sozinha em ~10 s (e o watchdog de hardware em 30 s, se o pânico não
# reiniciar). "lento" fixa antes a CPU em 408 MHz (vdd_arm 0,95 V), o pior caso.
# Se a placa não voltar (alarme contínuo), desligue e ligue no botão.
#
# Só com a impressora parada e fria. Uso: sudo bash ~/sk1/system/teste-reinicio.sh [lento]
set -euo pipefail
[ "$(id -u)" -eq 0 ] || { echo "rode com sudo"; exit 1; }
estado=$(curl -s -m 5 "localhost:7125/printer/objects/query?print_stats=state" | grep -o '"state":"[a-z]*"' || true)
case "$estado" in *printing*|*paused*) echo "impressora imprimindo: cancelado"; exit 1;; esac

C=/sys/devices/system/cpu/cpu0/cpufreq
if [ "${1:-}" = lento ]; then
    echo 408000 > $C/scaling_min_freq
    echo 408000 > $C/scaling_max_freq
fi
sleep 2
echo "antes do pânico: $(cat $C/scaling_cur_freq) kHz, vdd_arm $(cat /sys/class/regulator/regulator.5/microvolts) uV"
logger -t sk1-teste "pânico de teste: $(cat $C/scaling_cur_freq) kHz, vdd_arm $(cat /sys/class/regulator/regulator.5/microvolts) uV"
sync; sleep 3; sync
echo c > /proc/sysrq-trigger
