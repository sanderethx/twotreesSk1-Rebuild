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
    check "CHECK homed=xyz" "eixos com home"
    check "CHECK pos purga_adaptativa X=163.0 Y=1.0" "START_PRINT completo, purga na borda da frente alinhada com a peça"
    check "CHECK pos etapas X=163.0 Y=1.0" "START_PRINT em etapas (ETAPAS=1) completo"
    check "CHECK pos purga_esquerda X=1.0 Y=55.0" "purga na borda esquerda quando a peça encosta na frente"
    check "CHECK soak_restante=0.000" "soak dividido em chamadas de MAX minutos"
    check "CHECK set_fan Side_fan=0.50" "M106 P2 vai para a ventoinha lateral"
    check "CHECK set_fan Filter_fan=1.00" "M106 P3 (e o ABS) ligam o filtro"
    check "CHECK set_fan Side_fan=0.00" "M107 P2 desliga a lateral"
    check "CHECK set_fan Filter_fan=0.00" "M107 P3 desliga o filtro"
    check "CHECK pos end_print X=10.0 Y=245.0" "END_PRINT completo (estacionou)"
    check "CHECK pos test_speed X=236.0 Y=236.0" "TEST_SPEED completo"
    if grep -qiE "^(Config error|Error|Internal error)|Unknown command" "$OUT/klippy.log"; then
        echo "  FALHA erros no log:"; grep -iE "^(Config error|Error|Internal error)|Unknown command" "$OUT/klippy.log" | head -5
        fail=1
    fi
done
exit $fail
