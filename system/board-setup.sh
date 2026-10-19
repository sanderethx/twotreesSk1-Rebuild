#!/bin/bash
# Ajustes de hardware da TwoTrees SK1 num Armbian "mkspi" (rodar como root).
# Os mesmos ajustes são gravados offline na imagem por scripts/build_image.py.
#
#   - overlay oficial rk3328-mkspi-disable-lcd-spi: desliga a LCD/touch SPI da
#     MKS PI e ativa a UART1 (tela TJC em /dev/ttyS1)
#   - overlay sk1 (system/sk1.dts): Wi-Fi AP6212 na SDIO1 e SPI0 como na fábrica
#   - firmware do AP6212 com o nome da placa
#   - serviço sk1-wifi-setup: Wi-Fi a partir de /boot/sk1-wifi.txt
set -euo pipefail
REPO="${1:-$(cd "$(dirname "$0")/.." && pwd)}"
ENV=/boot/armbianEnv.txt

# set_list CHAVE ADICIONAR REMOVER: mantém a lista "CHAVE=a b c" no armbianEnv
set_list() {
    local key=$1 add=$2 del=$3 cur
    cur=$(sed -n "s/^$key=//p" $ENV | head -1)
    cur=$(echo " $cur " | sed "s/ $del / /g; s/ $add / /g" | xargs)
    sed -i "/^$key=/d" $ENV
    echo "$key=$(echo "$cur $add" | xargs)" >> $ENV
}

[ -f /boot/dtb/rockchip/overlay/rockchip-rk3328-mkspi-disable-lcd-spi.dtbo ] || {
    echo "Overlay rk3328-mkspi-disable-lcd-spi não encontrado"; exit 1; }
grep -q '^overlay_prefix=' $ENV || echo "overlay_prefix=rockchip" >> $ENV
set_list overlays rk3328-mkspi-disable-lcd-spi rk3328-uart1
install -d /boot/overlay-user
dtc -@ -q -I dts -O dtb -o /boot/overlay-user/sk1.dtbo "$REPO/system/sk1.dts"
rm -f /boot/overlay-user/sk1-wifi.dtbo
set_list user_overlays sk1 sk1-wifi
grep -E '^(overlay_prefix|overlays|user_overlays)=' $ENV

for ext in bin txt; do
    install -m 644 "$REPO/system/wifi/brcmfmac43430-sdio.$ext" \
        "/lib/firmware/brcm/brcmfmac43430-sdio.mks,rk3328-mkspi.$ext"
done

install -m 755 "$REPO/system/firstboot/sk1-wifi-setup" /usr/local/sbin/sk1-wifi-setup
install -m 644 "$REPO/system/firstboot/sk1-wifi-setup.service" /etc/systemd/system/
[ -f /boot/sk1-wifi.txt ] || install -m 644 "$REPO/system/firstboot/sk1-wifi.txt" /boot/sk1-wifi.txt
systemctl daemon-reload
systemctl enable sk1-wifi-setup.service
echo "Reinicie para aplicar os overlays."
