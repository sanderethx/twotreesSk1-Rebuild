; Teste em modo batch (sem hardware): config + macros usadas pela tela e pelo fatiador
; (o probe simulado dá alturas falsas: a malha medida aqui fica absurda, por isso
; o START_PRINT usa a malha salva e a medição fica para o fim)
G28
Z_TILT_ADJUST
CHECK_STATUS
START_PRINT BED=0 EXTRUDER=0 MESH=0
G1 X100 Y100 F6000
G2 X120 Y100 I10 J0 F3000
END_PRINT
CANCEL_PRINT
SET_FAN_SPEED FAN=Side_fan SPEED=1
SET_FAN_SPEED FAN=Filter_fan SPEED=0
SET_PIN PIN=caselight VALUE=1
INVERT
SET_FILAMENT_SENSOR SENSOR=fila ENABLE=1
SET_GCODE_OFFSET Z_ADJUST=+0.01
SET_HEATER_TEMPERATURE heater=extruder TARGET=0
G29
TEST_SPEED ITERATIONS=1
BED_MESH_CALIBRATE
