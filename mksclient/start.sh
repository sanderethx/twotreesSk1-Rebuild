#!/bin/bash
# Inicia o mksclient (tela TJC da TwoTrees SK1) no sistema novo.
# Substitui /home/mks/Desktop/myfile/klipper_twotree_sk1/start.sh de fábrica.
set -u

OPT=/opt/mksclient
APP=/home/mks/Desktop/myfile/klipper_twotree_sk1

# 1) Mesmo ajuste de registrador do start.sh original (GRF 0xff100028)
"$OPT/bin/io" -4 0xff100028 0x010000

# 2) GPIO2_B7 ("gpio79" no kernel 5.16) como saída em nível baixo.
#    No kernel 6.x a numeração legada mudou; localiza o banco pelo rótulo.
gpio_line=15   # B7 = 8 + 7
for chip in /sys/class/gpio/gpiochip*; do
    if [ "$(cat "$chip/label" 2>/dev/null)" = "gpio2" ]; then
        n=$(( $(cat "$chip/base") + gpio_line ))
        [ -d /sys/class/gpio/gpio$n ] || echo $n > /sys/class/gpio/export
        echo out > /sys/class/gpio/gpio$n/direction
        break
    fi
done

exec "$APP/build/mksclient" localhost >/dev/null 2>&1
