#!/bin/bash
# Registros persistentes e watchdog do sistema (SK1 / Armbian)
#
# 1. Desliga o armbian-ramlog: por padrão o Armbian guarda /var/log (inclusive o
#    journal) em RAM e só copia para o eMMC uma vez por dia; num travamento os
#    registros somem.
# 2. Journal persistente no eMMC (/var/log/journal, até 50 MB, gravado a cada
#    30 s). O harden.sh antigo deixava Storage=volatile: em 27/10 a placa travou
#    imprimindo e o journal do boot travado se perdeu ao desligar.
# 3. Pânico em travamento do kernel (soft/hard lockup, oops): o kernel reinicia a
#    placa em 10 s e o motivo fica no journal do boot anterior (journalctl -b -1).
# 4. Liga o watchdog de hardware do RK3328 (Synopsys DesignWare, /dev/watchdog):
#    se o sistema travar, o systemd deixa de "alimentar" o watchdog e a placa
#    reinicia sozinha em ~30 s, em vez de ficar parada até desligar na chave.
# 5. ramoops: o pânico/oops fica guardado na RAM e vai para /var/lib/systemd/pstore/.
#
# Uso (na impressora): sudo bash ~/sk1/system/logs-watchdog.sh && sudo reboot
set -euo pipefail
[ "$(id -u)" -eq 0 ] || { echo "rode com sudo"; exit 1; }

if [ -f /etc/default/armbian-ramlog ]; then
    sed -i 's/^ENABLED=true/ENABLED=false/' /etc/default/armbian-ramlog
    grep '^ENABLED' /etc/default/armbian-ramlog
fi

install -d /etc/systemd/journald.conf.d /var/log/journal
cat > /etc/systemd/journald.conf.d/sk1.conf <<'EOF'
# SK1: journal persistente (diagnóstico de travamentos)
[Journal]
Storage=persistent
SystemMaxUse=50M
SyncIntervalSec=30s
EOF
systemd-tmpfiles --create --prefix /var/log/journal
systemctl restart systemd-journald
journalctl --flush
journalctl --header | grep -m1 "File path"

# O kernel do Armbian (rockchip64) não tem os detectores de soft/hard lockup:
# só entram as chaves que existem (senão o systemd-sysctl acusa erro no boot).
{
    echo "# SK1: pânico do kernel -> reinicia em 10 s (em vez de ficar parado)"
    echo "kernel.panic = 10"
    echo "kernel.panic_on_oops = 1"
    for k in softlockup_panic hardlockup_panic; do
        [ -e /proc/sys/kernel/$k ] && echo "kernel.$k = 1"
    done
} > /etc/sysctl.d/90-sk1-travamento.conf
sysctl -p /etc/sysctl.d/90-sk1-travamento.conf

mkdir -p /etc/systemd/system.conf.d
cat > /etc/systemd/system.conf.d/sk1-watchdog.conf <<'EOF'
# SK1: watchdog de hardware (reinicia a placa se o sistema travar)
[Manager]
RuntimeWatchdogSec=30s
RebootWatchdogSec=2min
EOF
systemctl daemon-reexec
systemctl show -p RuntimeWatchdogUSec

# ramoops (overlay sk1.dts): o systemd-pstore carrega o módulo antes de arquivar
# o oops/pânico guardado na RAM para /var/lib/systemd/pstore/.
install -d /etc/systemd/system/systemd-pstore.service.d
printf '[Unit]\nWants=modprobe@ramoops.service\nAfter=modprobe@ramoops.service\n' \
    > /etc/systemd/system/systemd-pstore.service.d/ramoops.conf
systemctl daemon-reload

sync
echo "Pronto (não precisa reiniciar). Após um travamento: journalctl -b -1"
