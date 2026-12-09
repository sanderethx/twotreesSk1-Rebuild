#!/bin/bash
# Compila os firmwares da SK1 a partir das configs versionadas neste diretório.
#
# Uso (na impressora, usuário mks):
#   ./build_fw.sh mainboard    -> out/mainboard/klipper.bin
#   ./build_fw.sh toolhead     -> out/toolhead/klipper.bin  (com Katapult)
#   ./build_fw.sh katapult     -> out/katapult/katapult.uf2 (gravar 1x por USB)
#   ./build_fw.sh katapult-mainboard -> out/katapult-mainboard/deployer.bin (1x pelo cartão M-TF)
#   ./build_fw.sh all          -> mainboard + toolhead
#
# Não grava nada: só compila. A gravação está em docs/firmware.md.
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
KLIPPER_DIR="${KLIPPER_DIR:-$HOME/klipper}"
KATAPULT_DIR="${KATAPULT_DIR:-$HOME/katapult}"
OUT="${OUT:-$HERE/out}"

build() {
    local name=$1 src=$2 config=$3 artifact=$4
    echo "==> $name: $(basename "$config") em $src"
    cp "$config" "$src/.config"
    make -C "$src" olddefconfig >/dev/null
    make -C "$src" clean >/dev/null
    make -C "$src" -j"$(nproc)" >/dev/null
    mkdir -p "$OUT/$name"
    cp "$src/out/$artifact" "$OUT/$name/"
    [ -f "$src/out/klipper.dict" ] && cp "$src/out/klipper.dict" "$OUT/$name/"
    cp "$src/.config" "$OUT/$name/config.resolved"
    git -C "$src" describe --always --tags --dirty > "$OUT/$name/version.txt"
    echo "    $OUT/$name/$artifact ($(cat "$OUT/$name/version.txt"))"
}

case "${1:-}" in
    mainboard) build mainboard "$KLIPPER_DIR" "$HERE/mainboard-stm32f401.config" klipper.bin ;;
    toolhead)  build toolhead "$KLIPPER_DIR" "$HERE/toolhead-rp2040.config" klipper.bin ;;
    toolhead-nobootloader)
               build toolhead-nobootloader "$KLIPPER_DIR" "$HERE/toolhead-rp2040-nobootloader.config" klipper.uf2 ;;
    katapult)  build katapult "$KATAPULT_DIR" "$HERE/katapult-rp2040.config" katapult.uf2 ;;
    katapult-mainboard)
               build katapult-mainboard "$KATAPULT_DIR" "$HERE/katapult-stm32f401.config" deployer.bin
               cp "$KATAPULT_DIR/out/katapult.bin" "$OUT/katapult-mainboard/" ;;
    all)       "$0" mainboard; "$0" toolhead ;;
    *) sed -n '2,10p' "$0"; exit 1 ;;
esac
