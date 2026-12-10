#!/bin/bash
# Instala o sk1-atualiza-mcus: grava o Klipper nas placas sozinho depois de atualizar
# o Klipper do host, e a macro ATUALIZAR_PLACAS para pedir a gravação na hora.
# Uso (na impressora, sem impressão em andamento): sudo bash ~/sk1/firmware/instalar_servico.sh
set -euo pipefail
[ "$(id -u)" -eq 0 ] || { echo "rode com sudo"; exit 1; }
DIR=$(cd "$(dirname "$0")" && pwd)
REPO=$(cd "$DIR/.." && pwd)
PD=/home/mks/printer_data
ASVC=$PD/moonraker.asvc

ESTADO=$(curl -s localhost:7125/printer/objects/query?print_stats | grep -o '"state":"[a-z]*"' || true)
case "$ESTADO" in *printing*|*paused*) echo "Impressão em andamento ($ESTADO): rode depois."; exit 1;; esac

python3 -B -c "import ast,sys; ast.parse(open(sys.argv[1]).read())" "$DIR/sk1_atualiza_mcus.py"
install -d -o mks -g mks $PD/atualiza-mcus
install -m 644 -o mks -g mks "$REPO/config/macros/atualiza-placas.cfg" $PD/config/macros/atualiza-placas.cfg

install -m 644 "$DIR/sk1-atualiza-mcus.service" /etc/systemd/system/sk1-atualiza-mcus.service
systemctl daemon-reload
systemctl enable sk1-atualiza-mcus.service
systemctl restart sk1-atualiza-mcus.service

if [ -f "$ASVC" ] && ! grep -qx sk1-atualiza-mcus "$ASVC"; then
    echo sk1-atualiza-mcus >> "$ASVC"
    chown mks:mks "$ASVC"
    systemctl restart moonraker.service
fi

sync
sleep 2
systemctl --no-pager --lines=5 status sk1-atualiza-mcus.service || true
echo
echo "Falta carregar a macro nova: RESTART no console (ou reinicie a impressora)."
echo "Se as placas estiverem com versão diferente do host, a gravação começa em ~1 min."
