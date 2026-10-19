#!/bin/bash
# Ajustes do sistema para a SK1: menos serviços, menos escrita no eMMC,
# SSH só por chave. Rodar como root. Pode ser rodado de novo.
set -euo pipefail
[ "$(id -u)" = 0 ] || { echo "Rode como root (sudo)."; exit 1; }

echo "== Serviços desnecessários numa impressora (1 GB de RAM)"
for s in cups.service cups-browsed.service brltty.service bluetooth.service \
         ModemManager.service strongswan.service strongswan-starter.service \
         openvpn.service smartmontools.service sysstat.service \
         unattended-upgrades.service apt-daily.timer apt-daily-upgrade.timer; do
    if systemctl list-unit-files "$s" --no-legend 2>/dev/null | grep -q .; then
        systemctl disable --now "$s" >/dev/null 2>&1 || true
        echo "  desativado: $s"
    fi
done
# Atualizações automáticas desligadas de propósito: um "apt upgrade" no meio de
# uma impressão pode reiniciar serviços. Atualizar pelo Mainsail, com a
# impressora parada.

echo "== Logs do sistema em memória (preserva o eMMC)"
install -d /etc/systemd/journald.conf.d
cat > /etc/systemd/journald.conf.d/sk1.conf <<'EOF'
[Journal]
Storage=volatile
RuntimeMaxUse=32M
EOF
systemctl restart systemd-journald
if [ -f /etc/default/armbian-ramlog ]; then
    sed -i 's/^ENABLED=.*/ENABLED=true/' /etc/default/armbian-ramlog
    echo "  armbian-ramlog: ativo (/var/log em RAM, gravado periodicamente)"
fi

echo "== Relógio"
systemctl enable --now systemd-timesyncd >/dev/null 2>&1 || true

echo "== SSH"
KEYS=/home/mks/.ssh/authorized_keys
if [ -s "$KEYS" ]; then
    install -d /etc/ssh/sshd_config.d
    cat > /etc/ssh/sshd_config.d/sk1.conf <<'EOF'
PasswordAuthentication no
KbdInteractiveAuthentication no
PermitRootLogin no
EOF
    sshd -t && systemctl reload ssh
    echo "  login só por chave (chaves em $KEYS)"
else
    echo "  $KEYS vazio: login por senha mantido para não trancar o acesso"
fi
