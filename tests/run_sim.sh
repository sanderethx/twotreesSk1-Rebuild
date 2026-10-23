#!/bin/bash
# Roda a configuração (só módulos nativos) no Klipper em modo batch (sem
# hardware), contra um ou mais checkouts do Klipper, e confere que as macros
# usadas pela tela e pelo fatiador rodam sem erro.
#
# Uso: tests/run_sim.sh ~/ref/klipper-v0.13.0 [~/ref/klipper-master ...]
# Requer: python com cffi/greenlet/jinja2/pyserial, gcc, arm-none-eabi-gcc.
set -uo pipefail
REPO="$(cd "$(dirname "$0")/.." && pwd)"
WORK="${WORK:-$HOME/sk1-sim}"
fail=0

for KLIPPER in "$@"; do
    name=$(basename "$KLIPPER")
    echo "################ $name"
    OUT="$WORK/$name"; rm -rf "$OUT"; mkdir -p "$OUT"
    KLIPPER_DIR="$KLIPPER" OUT="$OUT/fw" bash "$REPO/firmware/build_fw.sh" mainboard >/dev/null
    KLIPPER_DIR="$KLIPPER" OUT="$OUT/fw" bash "$REPO/firmware/build_fw.sh" toolhead >/dev/null

    # printer_data de teste
    export HOME="$OUT/home"
    CFG="$HOME/printer_data/config"
    mkdir -p "$CFG" "$HOME/printer_data/gcodes"
    cp -r "$REPO/config/." "$CFG/"
    cp "$REPO/tests/sim_check.cfg" "$CFG/macros/zz_sim_check.cfg"
    : > "$CFG/timelapse.cfg"

    python "$KLIPPER/klippy/klippy.py" "$CFG/printer.cfg" \
        -i "$REPO/tests/sim.gcode" -o "$OUT/mcu.serial" -l "$OUT/klippy.log" \
        -d "$OUT/fw/mainboard/klipper.dict" -d "MKS_THR=$OUT/fw/toolhead/klipper.dict"
    rc=$?
    echo "klippy saiu com código $rc"
    [ $rc -eq 0 ] || fail=1

    check() {
        if grep -q -- "$1" "$OUT/klippy.log"; then echo "  OK   $2"
        else echo "  FALHA $2  (esperado: $1)"; fail=1; fi
    }
    check "CHECK z_tilt applied=True" "z_tilt aplicado"
    check "CHECK homed=xyz"          "eixos com home"
    check "START_PRINT finalizado"    "START_PRINT completo"
    check "Impressao finalizada"      "END_PRINT completo"
    check "TEST_SPEED concluído"      "TEST_SPEED completo"
    if grep -qiE "^(Config error|Error|Internal error)|Unknown command" "$OUT/klippy.log"; then
        echo "  FALHA erros no log:"; grep -iE "^(Config error|Error|Internal error)|Unknown command" "$OUT/klippy.log" | head -5
        fail=1
    fi
done
exit $fail
