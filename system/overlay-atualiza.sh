#!/bin/bash
# Recompila system/sk1.dts e instala em /boot/overlay-user/sk1.dtbo, depois de
# testar a aplicação sobre o DTB atual da placa (fdtoverlay). Vale no próximo boot.
# Também faz o systemd-pstore carregar o ramoops antes de arquivar os registros.
# Uso (na impressora, parada): sudo bash ~/sk1/system/overlay-atualiza.sh
set -euo pipefail
[ "$(id -u)" -eq 0 ] || { echo "rode com sudo"; exit 1; }
DIR=$(cd "$(dirname "$0")" && pwd)
. /boot/armbianEnv.txt 2>/dev/null || true
BASE=/boot/dtb/${fdtfile:-rockchip/rk3328-mkspi.dtb}
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
dtc -@ -q -I dts -O dtb -o "$T/sk1.dtbo" "$DIR/sk1.dts"
OV=(); for o in $overlays; do OV+=("/boot/dtb/rockchip/overlay/${overlay_prefix:-rockchip}-$o.dtbo"); done
fdtoverlay -i "$BASE" -o "$T/teste.dtb" "${OV[@]}" "$T/sk1.dtbo"
fdtget "$T/teste.dtb" /reserved-memory/ramoops@30000000 compatible
cp /boot/overlay-user/sk1.dtbo "/boot/overlay-user/sk1.dtbo.bak-$(date +%Y%m%d%H%M)"
install -m 644 "$T/sk1.dtbo" /boot/overlay-user/sk1.dtbo
install -d /etc/systemd/system/systemd-pstore.service.d
printf '[Unit]\nWants=modprobe@ramoops.service\nAfter=modprobe@ramoops.service\n' \
    > /etc/systemd/system/systemd-pstore.service.d/ramoops.conf
systemctl daemon-reload
sync
echo "Overlay instalado (backup em /boot/overlay-user/). Reinicie a placa para aplicar."
