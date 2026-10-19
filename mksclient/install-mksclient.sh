#!/bin/bash
# Instala o mksclient (tela da TwoTrees SK1) num sistema novo.
# Rodar como root: sudo ./install-mksclient.sh
#
# O binário é o original de fábrica (vendor/app/mksclient). As bibliotecas
# antigas que ele exige (boost 1.67, python 3.7, wpa_client) ficam isoladas em
# /opt/mksclient/lib e só são vistas por ele (LD_LIBRARY_PATH no serviço).
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
V="$HERE/vendor"
OPT=/opt/mksclient
HOME_MKS=/home/mks
APP=$HOME_MKS/Desktop/myfile/klipper_twotree_sk1

[ "$(id -u)" = 0 ] || { echo "rode como root"; exit 1; }
id mks >/dev/null

# Dependências: scripts de miniatura (gene4.py, simage_to_png.py) e comandos
# que o mksclient chama no menu de Wi-Fi ("ifconfig wlan0" para ler o IP; sem
# ele a tela fica presa na página de conexão)
apt-get install -y --no-install-recommends python3-numpy python3-pil net-tools

install -d "$OPT/lib" "$OPT/bin"
install -m 0644 "$V"/lib/libboost_system.so.1.67.0 "$V"/lib/libpython3.7m.so.1.0 \
    "$V"/lib/libwpa_client.so "$OPT/lib/"
ln -sf libpython3.7m.so.1.0 "$OPT/lib/libpython3.7m.so.1"
install -m 0755 "$V/bin/io" "$OPT/bin/io"
install -m 0755 "$HERE/start.sh" "$OPT/start.sh"

# Caminhos fixos dentro do binário
install -d -o mks -g mks "$APP/build" "$HOME_MKS/simage_space"
# Binário corrigido (laço sem pausa da handle_preview; ver patch_mksclient.py)
install -m 0755 -o mks -g mks "$V/app/mksclient-patched" "$APP/build/mksclient"
install -m 0644 -o mks -g mks "$V/app/script.py" "$APP/build/script.py"
[ -f "$APP/build/database.db" ] || \
    install -m 0664 -o mks -g mks "$V/app/database.db" "$APP/build/database.db"
[ -f "$APP/local_conf.ini" ] || \
    install -m 0664 -o mks -g mks "$V/app/local_conf.ini" "$APP/local_conf.ini"
install -m 0644 -o mks -g mks "$V/app/simage_to_png.py" "$APP/simage_to_png.py"
install -m 0644 -o mks -g mks "$V/app/gene4.py" "$HOME_MKS/gene4.py"
install -m 0755 -o mks -g mks "$V/lib/libColPic.so" "$HOME_MKS/libColPic.so"
echo "ver:SK1-modernizado $(date +%Y%m%d)" > "$HOME_MKS/iso_version.txt"
chown mks:mks "$HOME_MKS/iso_version.txt"

# Checagem: todas as bibliotecas resolvidas?
if LD_LIBRARY_PATH="$OPT/lib" ldd "$APP/build/mksclient" | grep -q "not found"; then
    LD_LIBRARY_PATH="$OPT/lib" ldd "$APP/build/mksclient" | grep "not found"
    echo "ERRO: bibliotecas faltando"; exit 1
fi

install -m 0644 "$HERE/mksclient.service" /etc/systemd/system/mksclient.service
systemctl daemon-reload
systemctl enable mksclient.service
echo "mksclient instalado. Iniciar: systemctl start mksclient"
