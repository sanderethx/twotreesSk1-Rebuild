#!/bin/bash
# Instala o sistema da TwoTrees SK1 num Armbian (mkspi, Debian 13) recém-gravado.
#
# Uso, como root, com este repositório em /home/mks/sk1:
#   sudo /home/mks/sk1/scripts/install.sh [--no-shaketune] [--restore DIR]
#
#   --restore DIR   pasta com os arquivos salvos da instalação antiga
#                   (saved_variables.cfg); opcional
#   --no-shaketune  não instala o Shake&Tune
#
# Pode ser rodado de novo: cada etapa verifica o que já existe.
# Não grava firmware nas placas (ver docs/firmware.md).
set -euo pipefail

REPO="$(cd "$(dirname "$0")/.." && pwd)"
U=mks
H=/home/$U
PD=$H/printer_data
WITH_SHAKETUNE=1
RESTORE=""

KLIPPER_REPO=https://github.com/Klipper3d/klipper.git
MOONRAKER_REPO=https://github.com/Arksine/moonraker.git
KATAPULT_REPO=https://github.com/Arksine/katapult.git
TIMELAPSE_REPO=https://github.com/mainsail-crew/moonraker-timelapse.git
SHAKETUNE_REPO=https://github.com/Frix-x/klippain-shaketune.git
MAINSAIL_ZIP=https://github.com/mainsail-crew/mainsail/releases/latest/download/mainsail.zip

while [ $# -gt 0 ]; do
    case "$1" in
        --no-shaketune) WITH_SHAKETUNE=0 ;;
        --restore) RESTORE="$2"; shift ;;
        *) sed -n '2,13p' "$0"; exit 1 ;;
    esac
    shift
done

step() { echo; echo "######## $*"; }
as_mks() { sudo -u $U -H bash -c "$*"; }

# Versão estável mais recente de um repositório git (maior tag vX.Y.Z)
checkout_latest_tag() {
    local dir=$1 tag
    tag=$(sudo -u $U git -C "$dir" tag -l 'v*' --sort=-v:refname \
          | grep -E '^v[0-9]+\.[0-9]+\.[0-9]+$' | head -1)
    sudo -u $U git -C "$dir" reset -q --hard "$tag"
    echo "  $(basename "$dir"): $tag"
}

clone() {   # clone URL DIR  (como mks)
    [ -d "$2/.git" ] || as_mks "git clone -q '$1' '$2'"
}

# ---------------------------------------------------------------------------
step "Verificações"
[ "$(id -u)" = 0 ] || { echo "Rode como root (sudo)."; exit 1; }
[ "$(uname -m)" = aarch64 ] || { echo "Esperado aarch64 (MKS PI)."; exit 1; }
[ -f /boot/armbianEnv.txt ] || { echo "Não parece Armbian (/boot/armbianEnv.txt)."; exit 1; }
[ "$REPO" = "$H/sk1" ] || { echo "Coloque o repositório em $H/sk1 (está em $REPO)."; exit 1; }

# ---------------------------------------------------------------------------
step "Usuário $U"
if ! id $U >/dev/null 2>&1; then
    adduser --disabled-password --gecos "" $U
    echo "Defina a senha do usuário $U:"
    passwd $U
fi
usermod -aG sudo,dialout,tty,video $U
chmod 755 $H          # nginx (www-data) precisa ler ~/mainsail
install -d -m 700 -o $U -g $U $H/.ssh
if ! grep -qF -f "$REPO/keys/authorized_keys" $H/.ssh/authorized_keys 2>/dev/null; then
    cat "$REPO/keys/authorized_keys" >> $H/.ssh/authorized_keys
fi
chown $U:$U $H/.ssh/authorized_keys; chmod 600 $H/.ssh/authorized_keys
chown -R $U:$U "$REPO"
# Durante a instalação o mks usa sudo sem senha (os instaladores oficiais pedem)
echo "$U ALL=(ALL) NOPASSWD: ALL" > /etc/sudoers.d/90-sk1-install
chmod 440 /etc/sudoers.d/90-sk1-install
trap 'rm -f /etc/sudoers.d/90-sk1-install' EXIT

# ---------------------------------------------------------------------------
step "UART1 (tela em /dev/ttyS1)"
OVL=/boot/dtb/rockchip/overlay/rockchip-rk3328-uart1.dtbo
[ -f "$OVL" ] || { echo "Overlay não encontrado: $OVL"; exit 1; }
ENV=/boot/armbianEnv.txt
grep -q '^overlay_prefix=' $ENV || echo "overlay_prefix=rockchip" >> $ENV
if grep -q '^overlays=' $ENV; then
    grep -qE '^overlays=.*\brk3328-uart1\b' $ENV || sed -i 's/^overlays=\(.*\)/overlays=\1 rk3328-uart1/' $ENV
else
    echo "overlays=rk3328-uart1" >> $ENV
fi
grep -E '^overlay' $ENV

# ---------------------------------------------------------------------------
step "Pacotes do sistema"
apt-get update
apt-get install -y --no-install-recommends \
    device-tree-compiler \
    git curl unzip ca-certificates sudo \
    python3 python3-venv python3-virtualenv python3-dev libffi-dev \
    build-essential pkg-config libncurses-dev libusb-dev libusb-1.0-0 \
    gcc-arm-none-eabi binutils-arm-none-eabi libnewlib-arm-none-eabi \
    stm32flash dfu-util \
    nginx ffmpeg \
    python3-numpy python3-pil

# ---------------------------------------------------------------------------
step "Wi-Fi da placa (AP6212/BCM43430 em SDIO1)"
# O DTB "mkspi" do Armbian não ativa a SDIO1; o overlay replica o DTB de fábrica
install -d /boot/overlay-user
dtc -@ -q -I dts -O dtb -o /boot/overlay-user/sk1-wifi.dtbo "$REPO/system/sk1-wifi.dts"
if grep -q '^user_overlays=' $ENV; then
    grep -qE '^user_overlays=.*\bsk1-wifi\b' $ENV || sed -i 's/^user_overlays=\(.*\)/user_overlays=\1 sk1-wifi/' $ENV
else
    echo "user_overlays=sk1-wifi" >> $ENV
fi
# Firmware do módulo, com o nome específico da placa (não é sobrescrito pelo
# pacote armbian-firmware): brcmfmac43430-sdio.<compatible>.{bin,txt}
for ext in bin txt; do
    install -m 644 "$REPO/system/wifi/brcmfmac43430-sdio.$ext" \
        "/lib/firmware/brcm/brcmfmac43430-sdio.mks,rk3328-mkspi.$ext"
done
grep -E '^user_overlays' $ENV

# ---------------------------------------------------------------------------
step "Estrutura printer_data e caminhos antigos que a tela usa"
as_mks "mkdir -p $PD/config $PD/logs $PD/gcodes $PD/comms $PD/systemd $PD/timelapse"
for pair in klipper_config:config klipper_logs:logs gcode_files:gcodes; do
    old=${pair%%:*}; new=${pair##*:}
    if [ -e "$H/$old" ] && [ ! -L "$H/$old" ]; then
        mv "$H/$old" "$H/$old.antigo.$(date +%s)"
    fi
    as_mks "ln -sfn $PD/$new $H/$old"
done

# ---------------------------------------------------------------------------
step "Configuração da impressora"
if [ ! -f $PD/config/printer.cfg ]; then
    as_mks "cp -r '$REPO/config/.' $PD/config/"
else
    echo "  printer.cfg já existe: mantido (repositório não sobrescreve)"
fi
if [ ! -f $PD/config/saved_variables.cfg ]; then
    if [ -n "$RESTORE" ] && [ -f "$RESTORE/saved_variables.cfg" ]; then
        install -o $U -g $U -m 644 "$RESTORE/saved_variables.cfg" $PD/config/
    else
        as_mks "printf '[Variables]\nwas_interrupted = False\n' > $PD/config/saved_variables.cfg"
    fi
fi
# mksclient restaura printer.cfg a partir deste arquivo se ele sumir
as_mks "cp $PD/config/printer.cfg $H/printer.cfg.bak"

# ---------------------------------------------------------------------------
step "Klipper"
clone $KLIPPER_REPO $H/klipper
checkout_latest_tag $H/klipper
as_mks "[ -d $H/klippy-env ] || python3 -m venv $H/klippy-env"
as_mks "$H/klippy-env/bin/pip install -q --upgrade pip"
as_mks "$H/klippy-env/bin/pip install -q -r $H/klipper/scripts/klippy-requirements.txt"
# Módulo de compatibilidade (link, fora do controle de versão do Klipper)
as_mks "ln -sfn $REPO/klipper/extras/twotrees_compat.py $H/klipper/klippy/extras/twotrees_compat.py"
grep -qx 'klippy/extras/twotrees_compat.py' $H/klipper/.git/info/exclude || \
    echo 'klippy/extras/twotrees_compat.py' >> $H/klipper/.git/info/exclude
cat > $PD/systemd/klipper.env <<EOF
KLIPPER_ARGS="$H/klipper/klippy/klippy.py $PD/config/printer.cfg -I $PD/comms/klippy.serial -l $PD/logs/klippy.log -a $PD/comms/klippy.sock"
EOF
chown $U:$U $PD/systemd/klipper.env
cat > /etc/systemd/system/klipper.service <<EOF
[Unit]
Description=Klipper 3D Printer Firmware SV1
Documentation=https://www.klipper3d.org/
After=network-online.target
Wants=udev.target

[Install]
WantedBy=multi-user.target

[Service]
Type=simple
User=$U
RemainAfterExit=yes
WorkingDirectory=$H/klipper
EnvironmentFile=$PD/systemd/klipper.env
ExecStart=$H/klippy-env/bin/python \$KLIPPER_ARGS
Restart=always
RestartSec=10
EOF
systemctl daemon-reload
systemctl enable klipper.service

# ---------------------------------------------------------------------------
step "Moonraker (instalador oficial)"
clone $MOONRAKER_REPO $H/moonraker
checkout_latest_tag $H/moonraker
as_mks "$H/moonraker/scripts/install-moonraker.sh -d $PD -c $PD/config/moonraker.conf"
# Serviços que o Moonraker pode reiniciar a pedido do Mainsail
ASVC=$PD/moonraker.asvc
for s in klipper moonraker mksclient crowsnest; do
    grep -qx "$s" $ASVC 2>/dev/null || echo "$s" >> $ASVC
done
chown $U:$U $ASVC

# ---------------------------------------------------------------------------
step "Timelapse"
clone $TIMELAPSE_REPO $H/moonraker-timelapse
as_mks "ln -sfn $H/moonraker-timelapse/component/timelapse.py $H/moonraker/moonraker/components/timelapse.py"
grep -qx 'moonraker/components/timelapse.py' $H/moonraker/.git/info/exclude || \
    echo 'moonraker/components/timelapse.py' >> $H/moonraker/.git/info/exclude
as_mks "ln -sfn $H/moonraker-timelapse/klipper_macro/timelapse.cfg $PD/config/timelapse.cfg"

# ---------------------------------------------------------------------------
step "Katapult (ferramenta de gravação da toolhead)"
clone $KATAPULT_REPO $H/katapult

# ---------------------------------------------------------------------------
if [ $WITH_SHAKETUNE = 1 ]; then
    step "Shake&Tune (instalador oficial)"
    clone $SHAKETUNE_REPO $H/klippain_shaketune
    as_mks "$H/klippain_shaketune/install.sh"
    if [ ! -f $PD/config/sk1/shaketune.cfg ]; then
        as_mks "printf '# Shake&Tune: diagnóstico de correias e ressonância (usa o ADXL345)\n[shaketune]\n' > $PD/config/sk1/shaketune.cfg"
    fi
    if ! grep -q '^\[include sk1/shaketune.cfg\]' $PD/config/printer.cfg; then
        sed -i 's|^\[include sk1/monitoring.cfg\]|&\n[include sk1/shaketune.cfg]|' $PD/config/printer.cfg
    fi
fi

# ---------------------------------------------------------------------------
step "Mainsail + nginx"
TMP=$(mktemp -d)
curl -fsSL -o $TMP/mainsail.zip $MAINSAIL_ZIP
rm -rf $H/mainsail && install -d -o $U -g $U $H/mainsail
unzip -q $TMP/mainsail.zip -d $H/mainsail && chown -R $U:$U $H/mainsail
rm -rf $TMP
install -m 644 "$REPO/scripts/nginx-mainsail.conf" /etc/nginx/sites-available/mainsail
ln -sfn /etc/nginx/sites-available/mainsail /etc/nginx/sites-enabled/mainsail
rm -f /etc/nginx/sites-enabled/default
nginx -t
systemctl enable --now nginx
systemctl reload nginx

# ---------------------------------------------------------------------------
step "Tela (mksclient)"
"$REPO/mksclient/install-mksclient.sh"

# ---------------------------------------------------------------------------
step "Ajustes do sistema"
"$REPO/scripts/harden.sh"

# ---------------------------------------------------------------------------
step "Concluído"
cat <<EOF
Versões:
  Klipper   $(git -C $H/klipper describe --tags --always)
  Moonraker $(git -C $H/moonraker describe --tags --always)
  Mainsail  $(cat $H/mainsail/.version 2>/dev/null || echo '?')

Próximos passos:
  1. Reinicie (ativa a UART1 da tela):  sudo reboot
  2. Grave os firmwares das placas:     docs/firmware.md
  3. Acesse o Mainsail:                  http://$(hostname -I | awk '{print $1}')/
EOF
