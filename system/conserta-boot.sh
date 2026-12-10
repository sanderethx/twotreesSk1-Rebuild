#!/bin/bash
# Conserta a partição de boot (FAT) depois de uma atualização do kernel que não terminou.
#
# Em 2026-12-09 a atualização do sistema pela Voyager (packagekit) desempacotou o kernel,
# os DTBs e o U-Boot novos, mas a configuração falhou: /boot/Image e /boot/dtb sumiram e,
# no reinício seguinte, o U-Boot parou ("Failed to load '/Image'"). Este script mostra o
# erro, termina a configuração (dpkg --configure -a) e, se ainda faltar, copia o kernel e
# os DTBs da versão em uso para /boot/Image e /boot/dtb.
#
# Uso (na impressora): sudo bash ~/sk1/system/conserta-boot.sh
set -uo pipefail
[ "$(id -u)" -eq 0 ] || { echo "rode com sudo"; exit 1; }
K=$(uname -r)

echo "== erro da última atualização (term.log)"
tail -n 400 /var/log/apt/term.log | grep -i -B4 -A2 "erro\|error\|fail\|falh" | tail -n 30
echo
echo "== dpkg --configure -a"
dpkg --configure -a
echo "(saída do dpkg: $?)"
echo

if [ ! -s /boot/Image ] && [ -s /boot/vmlinuz-$K ]; then
    echo "== /boot/Image ausente: copiando vmlinuz-$K"
    cp /boot/vmlinuz-$K /boot/Image
fi
if [ ! -s /boot/dtb/rockchip/rk3328-mkspi.dtb ] && [ -d /boot/dtb-$K ]; then
    echo "== /boot/dtb ausente: copiando dtb-$K"
    rm -rf /boot/dtb
    cp -r /boot/dtb-$K /boot/dtb
fi
sync

echo "== conferência"
ok=1
for f in /boot/Image /boot/uInitrd /boot/dtb/rockchip/rk3328-mkspi.dtb \
         /boot/dtb/rockchip/overlay/rockchip-rk3328-mkspi-disable-lcd-spi.dtbo /boot/overlay-user/sk1.dtbo; do
    if [ -s "$f" ]; then echo "ok    $f"; else echo "FALTA $f"; ok=0; fi
done
cmp -s /boot/Image /boot/vmlinuz-$K 2>/dev/null || [ ! -e /boot/vmlinuz-$K ] || echo "aviso: /boot/Image difere de vmlinuz-$K"
dpkg -l | awk '$1 !~ /^ii|^rc/ && NR>5 {print "pacote pendente:", $1, $2}'
[ $ok = 1 ] && echo "Boot consertado. Pode reiniciar: sudo reboot" || echo "Ainda falta arquivo: NÃO reinicie, me avise."
