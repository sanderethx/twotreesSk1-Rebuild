#!/bin/bash
# Registros persistentes e watchdog do sistema (SK1 / Armbian)
#
# 1. Desliga o armbian-ramlog: por padrão o Armbian guarda /var/log (inclusive o
#    journal) em RAM e só copia para o eMMC uma vez por dia; num travamento os
#    registros somem. Sem ele, o journal grava direto no eMMC (limite de 20 MB em
#    /etc/systemd/journald.conf.d/sk1.conf).
# 2. Liga o watchdog de hardware do RK3328 (Synopsys DesignWare, /dev/watchdog):
#    se o sistema travar, o systemd deixa de "alimentar" o watchdog e a placa
#    reinicia sozinha em ~30 s, em vez de ficar parada até desligar na chave.
#
# Uso (na impressora): sudo bash ~/sk1/system/logs-watchdog.sh && sudo reboot
set -euo pipefail
[ "$(id -u)" -eq 0 ] || { echo "rode com sudo"; exit 1; }

if [ -f /etc/default/armbian-ramlog ]; then
    sed -i 's/^ENABLED=true/ENABLED=false/' /etc/default/armbian-ramlog
    grep '^ENABLED' /etc/default/armbian-ramlog
fi

mkdir -p /etc/systemd/system.conf.d
cat > /etc/systemd/system.conf.d/sk1-watchdog.conf <<'EOF'
# SK1: watchdog de hardware (reinicia a placa se o sistema travar)
[Manager]
RuntimeWatchdogSec=30s
RebootWatchdogSec=2min
EOF
systemctl daemon-reexec
systemctl show -p RuntimeWatchdogUSec

sync
echo "Pronto. Reinicie com: sudo reboot  (o armbian-ramlog grava os registros no eMMC ao desligar)"
