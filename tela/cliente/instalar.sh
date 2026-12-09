#!/bin/bash
# Instala o sk1-tela como serviço e desativa o mksclient de fábrica.
# Uso (na impressora): sudo bash ~/sk1/tela/cliente/instalar.sh
set -euo pipefail

DIR=$(cd "$(dirname "$0")" && pwd)
ASVC=/home/mks/printer_data/moonraker.asvc

[ "$(id -u)" -eq 0 ] || { echo "rode com sudo"; exit 1; }
[ -f "$DIR/layout.json" ] || { echo "falta $DIR/layout.json"; exit 1; }

# para testes manuais que estejam usando a serial da tela
pkill -u mks -f "[s]k1tela.py" || true
pkill -u mks -f "[t]jc_tour.py" || true

if systemctl list-unit-files mksclient.service >/dev/null 2>&1; then
    systemctl disable --now mksclient.service || true
fi

install -m 644 "$DIR/sk1-tela.service" /etc/systemd/system/sk1-tela.service
systemctl daemon-reload
systemctl enable --now sk1-tela.service

# Moonraker: permite reiniciar o serviço pela interface web (e tira o mksclient)
if [ -f "$ASVC" ]; then
    # limpa o arquivo: bytes nulos e espaços (sobras de um desligamento) e o mksclient
    tr -d '\000' < "$ASVC" | sed 's/^[[:space:]]*//; s/[[:space:]]*$//; /^$/d; /^mksclient$/d' > "$ASVC.tmp"
    mv "$ASVC.tmp" "$ASVC"
    if ! grep -qx sk1-tela "$ASVC"; then
        echo sk1-tela >> "$ASVC"
        chown mks:mks "$ASVC"
        systemctl restart moonraker.service      # o Moonraker só lê o arquivo ao iniciar
    fi
fi

# grava tudo no eMMC já (o rootfs usa commit longo; desligar logo depois perdia os arquivos)
sync
sleep 3
systemctl --no-pager --lines=5 status sk1-tela.service
