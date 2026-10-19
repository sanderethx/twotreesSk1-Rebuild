#!/bin/bash
# Roda a configuração nova + twotrees_compat no Klipper em modo batch (sem
# hardware), contra um ou mais checkouts do Klipper, e confere as mensagens que
# a tela (mksclient) depende.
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
    printf '[Variables]\nwas_interrupted = False\n' > "$CFG/saved_variables.cfg"
    ln -sf "$REPO/klipper/extras/twotrees_compat.py" "$KLIPPER/klippy/extras/twotrees_compat.py"

    python "$KLIPPER/klippy/klippy.py" "$CFG/printer.cfg" \
        -i "$REPO/tests/sim.gcode" -o "$OUT/mcu.serial" -l "$OUT/klippy.log" \
        -d "$OUT/fw/mainboard/klipper.dict" -d "MKS_THR=$OUT/fw/toolhead/klipper.dict"
    rc=$?
    rm -f "$KLIPPER/klippy/extras/twotrees_compat.py"
    echo "klippy saiu com código $rc"
    [ $rc -eq 0 ] || fail=1

    check() {
        if grep -q -- "$1" "$OUT/klippy.log"; then echo "  OK   $2"
        else echo "  FALHA $2  (esperado: $1)"; fail=1; fi
    }
    check "MKS run M109"            "M109 avisa início"
    check "MKS M109 complete"       "M109 avisa fim (tela espera 'M109 complete')"
    check "MKS count=0"             "contador de sondagem começa em 0"
    check "MKS count=36"            "contador chega ao total da malha 6x6"
    check "CHECK z_tilt applied=True error=" "z_tilt expõe 'error'"
    check "RUN_SHELL_COMMAND ignorado: clear_plr" "macro vazia para clear_plr"
    if grep -qiE "^(Config error|Error|Internal error)|Unknown command" "$OUT/klippy.log"; then
        echo "  FALHA erros no log:"; grep -iE "^(Config error|Error|Internal error)|Unknown command" "$OUT/klippy.log" | head -5
        fail=1
    fi
done
exit $fail
