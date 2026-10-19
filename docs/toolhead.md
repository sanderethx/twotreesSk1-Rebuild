# Toolhead: placa T1 THR V1.0 (TwoTrees)

Identificada por foto. Anunciada como "Placa Thr V1.0 Klipper Hotend Canbus Original Two Trees Sk1", mas **na SK1 ela usa UART**, não CAN.

| Item | Valor |
|---|---|
| MCU | RP2040 + cristal de 12 MHz + flash SPI externa |
| Comunicação | **UART0 do RP2040 (RX0/TX0 = gpio1/gpio0)** → `/dev/ttyS0` do host, 250000 baud; `restart_method: command` (não há linha de reset ligada ao host) |
| Conector J2 (preto) | **4 vias: RX0, TX0, GND, VIN**. UART e alimentação no mesmo conector (pads TX0/RX0/VIN/GND no verso) |
| Gravação | Barra **"DOWNLOAD"/USB de 4 pinos: 5V, G, D+, D-** (já soldada). Botão **Bootloader** (canto inferior esquerdo) + botão **Reset** (canto superior esquerdo). Em modo BOOT, o RP2040 aparece como pendrive `RPI-RP2` e recebe o `klipper.uf2` |
| Driver | TMC2209 (sob o dissipador) |
| Etiquetas no verso | `1010固件` ("firmware 1010"), `C-00099-X-X-48`, `P0000002474` |

### Pinagem completa (diagrama do fabricante + conferida no `printer.cfg`/`fluidd.cfg`)

| Conector | Função | Pino RP2040 | Em uso hoje |
|---|---|---|---|
| E-MOTOR | EN / STEP / DIR | gpio10 / gpio5 / gpio4 | `[extruder]` (enable invertido) |
| E-MOTOR | TMC2209 UART / DIAG | gpio6 / gpio7 | `[tmc2209 extruder]` uart; DIAG não usado |
| HE (borne verde) | Aquecedor | gpio2 | `[extruder] heater_pin` |
| TH | Termistor | gpio26 (ADC0) | `[extruder] sensor_pin` |
| FAN | Ventoinha de peça | gpio3 | `[fan]` |
| VIN0 (J1 "Hotend FAN" e J6 "Board FAN") | Ventoinhas sempre ligadas | — (VIN direto) | sem controle |
| LED (J4, 5V) | LED | gpio23 | não usado |
| Z- (S/G/5V) | Probe | gpio25 | `[probe] pin: !gpio25` |
| X- | Endstop X | gpio24 | comentado (X usa PC1 da placa-mãe) |
| MT | Sensor de filamento | gpio29 | `[filament_switch_sensor fila]` no `fluidd.cfg` |
| (onboard) | ADXL345: DO/CS/SCK/DI | gpio12 / gpio13 / gpio14 / gpio15 | `[adxl345]` SPI por software |
| J2 | UART0 RX/TX | gpio1 / gpio0 | `[mcu MKS_THR] serial: /dev/ttyS0` |

Observação: o mksclient assina `heater_fan fan1`, que não existe no config atual (a ventoinha do hotend está ligada direto no VIN0). A tela simplesmente não recebe esse objeto.

### Configuração de compilação recomendada (Klipper novo)

```
[*] Enable extra low-level configuration options
    Micro-controller Architecture (Raspberry Pi RP2040/RP235x)
    Processor model (rp2040)
    Bootloader offset (No bootloader)          ← ou Katapult (16KiB), se optarmos por ele
    Flash chip (GENERIC_03H with CLKDIV 4)     ← evita o travamento no boot relatado na SK1
    Communication interface (UART0 on GPIO1/GPIO0)
    (250000) Baud rate for serial port
```

