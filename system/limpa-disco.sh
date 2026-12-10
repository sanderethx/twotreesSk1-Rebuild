#!/bin/bash
# Libera espaço no eMMC da SK1 (6,5 GB).
#
# 1. Apaga os pacotes .deb guardados pelo apt (/var/cache/apt/archives): as atualizações
#    do sistema pela Voyager (packagekit) baixam e nunca apagam; em 2026-12-10 eram 1,3 GB
#    e o disco estava em 97%. Também instala um gancho que apaga os .deb depois de cada
#    instalação, para não acumular de novo. A atualização pela Voyager continua igual.
# 2. Apaga os caches de download do pip/uv do usuário mks (refeitos se precisar).
# 3. Apaga os logs antigos já rodados (klippy.log.DATA, moonraker.log.DATA); os atuais ficam.
#
# Uso (na impressora): sudo bash ~/sk1/system/limpa-disco.sh
set -euo pipefail
[ "$(id -u)" -eq 0 ] || { echo "rode com sudo"; exit 1; }
H=/home/mks
antes=$(df --output=used -B1M / | tail -1)
df -h / | tail -1

echo "== cache do apt: $(du -sh /var/cache/apt/archives | cut -f1)"
apt-get clean
cat > /etc/apt/apt.conf.d/99sk1-limpa-cache <<'EOF'
// SK1: apaga os .deb baixados depois de cada instalação (o packagekit da Voyager os guardava)
DPkg::Post-Invoke { "rm -f /var/cache/apt/archives/*.deb /var/cache/apt/archives/partial/*.deb 2>/dev/null || true"; };
EOF

echo "== caches do pip/uv"
rm -rf $H/.cache/pip $H/.cache/uv

echo "== logs antigos"
find $H/printer_data/logs -maxdepth 1 \( -name "klippy.log.20*" -o -name "moonraker.log.20*" \) -print -delete

sync
depois=$(df --output=used -B1M / | tail -1)
df -h / | tail -1
echo "Liberados $((antes - depois)) MB."
