# Firmwares das placas

Compilar na impressora (ou no PC, com o mesmo Klipper):

```bash
~/sk1/firmware/build_fw.sh mainboard   # out/mainboard/klipper.bin
~/sk1/firmware/build_fw.sh katapult    # out/katapult/katapult.uf2   (1x)
~/sk1/firmware/build_fw.sh toolhead    # out/toolhead/klipper.bin
```

Sempre com a impressora **parada**. Depois de atualizar o Klipper pela interface web,
recompilar e regravar as duas placas. As duas têm Katapult (desde 2026-12-08), então
um comando faz tudo, sem cartão, botões ou abrir nada:

```bash
bash ~/sk1/firmware/atualiza_mcus.sh   # compila, grava toolhead e placa-mãe, religa o Klipper
```

### Automático: serviço sk1-atualiza-mcus

O serviço `sk1-atualiza-mcus` (`firmware/sk1_atualiza_mcus.py`, usuário mks, sem sudo)
roda esse script sozinho:

- **Depois de atualizar o Klipper pela Voyager**: quando a versão do host fica diferente
  da das placas por 1 min, ele grava as duas, mas só com a impressora parada, sem aquecer e
  sem outra atualização em curso. Funciona também se o Klipper voltar em erro por causa das
  placas antigas; nesse caso, vale a última versão lida delas.
- **Macro `ATUALIZAR_PLACAS`** (`config/macros/atualiza-placas.cfg`): pede a gravação na
  hora. Ela recusa se houver uma impressão em andamento ou pausada.

A gravação demora uns 3 min, com o Klipper desligado. O resultado aparece no console
(`sk1-atualiza: placas gravadas ...`) e em `logs/atualiza-mcus.log`. Se falhar, ele não
tenta de novo sozinho para a mesma versão: repita pela macro. Se algo der errado no
meio, o script religa o Klipper mesmo assim.

```bash
sudo bash ~/sk1/firmware/instalar_servico.sh       # instala (depois: RESTART no console)
python3 ~/sk1/firmware/sk1_atualiza_mcus.py --status  # versões e decisão, sem gravar
```

## Toolhead (T1 THR V1.0, RP2040)

### Primeira vez: copiar o original e gravar o Katapult (pela barra USB)

1. Desligar a impressora. Ligar a barra **DOWNLOAD** (5V, G, D+, D-) num cabo USB
   até o PC ou até a MKS PI.
2. Segurar **Bootloader**, apertar e soltar **Reset**, soltar **Bootloader**.
   Aparece o pendrive `RPI-RP2`.
3. **Copiar o firmware de fábrica** (2 MB de flash):
   `picotool save -a toolhead-fabrica.bin` (ou `picotool save -r 0x10000000 0x10200000 ...`).
   Guardar junto com `Arquivos Originais/`.
4. Copiar `out/katapult/katapult.uf2` para o `RPI-RP2`. A placa reinicia no Katapult
   (LED do conector "LED"/gpio23 piscando).

### Gravar/atualizar o Klipper (pela UART, sem abrir o cabeçote)

```bash
curl -X POST "localhost:7125/machine/services/stop?service=klipper"
~/klippy-env/bin/python ~/katapult/scripts/flashtool.py -d /dev/ttyS0 -b 250000 -r   # pede o Katapult
~/klippy-env/bin/python ~/katapult/scripts/flashtool.py -d /dev/ttyS0 -b 250000 -f ~/sk1/firmware/out/toolhead/klipper.bin
curl -X POST "localhost:7125/machine/services/start?service=klipper"
```

O `python3` do sistema não tem o pyserial: usar o do `klippy-env`.
```

Se o Klipper da toolhead não responder, entrar no Katapult com **duplo clique em
Reset** e repetir a segunda linha.

**Na primeira gravação (feita em 2026-10-19)** o Katapult não ficou esperando
sozinho: os restos do firmware de fábrica em `0x10004000` pareciam um programa
válido. Foi preciso o **duplo clique em Reset** (LED vermelho piscando = Katapult
esperando) antes do `flashtool.py ... -f klipper.bin`. Com o Klipper novo
gravado, as atualizações usam `-r` (o próprio Klipper chama o Katapult).

Backup do firmware de fábrica da toolhead (flash inteira, 1 MB):
`Arquivos Originais/toolhead-fabrica-rp2040.bin`
(SHA-256 `8e506e47...0d3a7`). Para voltar: modo BOOT e
`picotool load -x toolhead-fabrica-rp2040.bin -t bin -o 0x10000000`.

### Plano B (sem Katapult)

`build_fw.sh toolhead-nobootloader` gera `klipper.uf2`; gravar pelo modo BOOT
(passos 1, 2 e copiar o `.uf2`).

## Placa-mãe (MKS SKIPR Mini V1.0, STM32F401)

Placa única "TWO TREES T1 V1.0": host RK3328 + microcontrolador STM32 na mesma
placa, ligados por USB interna (PA11/PA12). O bootloader de fábrica ocupa 32 KiB
(`0x08000000`) e grava o firmware em `0x08008000` a partir do cartão **M-TF**
do microcontrolador (SPI2: SCK PB13, MISO PB14, MOSI PB15, CS PB12, detecção PC6).
Depois de gravar, ele renomeia o arquivo para `.CUR`. É o mesmo esquema das
placas Makerbase da Elegoo (`ZNP_ROBIN_NANO.bin`) e da QIDI (`X_4.bin`), que o
Klipper já suporta.

**Nome do arquivo:** `mks_skipr_mini.bin`, confirmado pelo tutorial oficial da
TwoTrees (https://wiki.twotrees3d.com/en/3DPrinterSeries/SK1/Firmwarerefreshtutorial):
o arquivo vai na raiz de um cartão TF, que entra no slot ao lado da USB-C
"H-USB" (é preciso abrir a base da impressora); depois é só religar. Depois de
gravado, o bootloader o renomeia para `mks_skipr_mini.CUR`.

A TwoTrees fabricou duas variantes da SK1, identificadas pela primeira linha do
`printer.cfg` de fábrica: `SK1_2.21704170L` ("L") e `SK1_2.23007221S` ("S").
Esta configuração é da variante **S**.

### Katapult (instalado em 2026-12-08)

O bootloader de fábrica da Makerbase (32 KiB, gravava pelo cartão M-TF) foi
trocado pelo **Katapult** (`katapult-stm32f401.config`). O Klipper continua em
`0x08008000`, então `mainboard-stm32f401.config` não mudou. Atualizar:

```bash
curl -X POST "localhost:7125/machine/services/stop?service=klipper"
PY=~/klippy-env/bin/python; FT=~/katapult/scripts/flashtool.py
$PY $FT -d /dev/serial/by-id/usb-Klipper_stm32f401xc_*-if00 -r          # pede o Katapult
$PY $FT -d /dev/serial/by-id/usb-katapult_stm32f401xc_*-if00 -f ~/sk1/firmware/out/mainboard/klipper.bin
curl -X POST "localhost:7125/machine/services/start?service=klipper"
```

Se o Klipper da placa-mãe não responder, entrar no Katapult com **duplo clique
no RESET do MCU** e repetir a segunda linha.

**Como foi instalado (sem botões):** `build_fw.sh katapult-mainboard` gera o
`deployer.bin`. Renomeado para `mks_skipr_mini.bin` na raiz de um microSD FAT32
no slot M-TF, o bootloader de fábrica o gravou em `0x08008000`; ao rodar, ele
gravou o Katapult em `0x08000000` e ficou esperando o Klipper, gravado então
pela USB. O modo DFU pelos botões não funcionou (o MCU reiniciava, mas voltava
no Klipper: BOOT0 não ficava ativo). O cartão M-TF não é mais lido.

### C. Modo DFU (plano B: recuperação)

Botões **BOOT0** e **RESET** (do MCU, ao lado do "H-RST" do host): segurar
BOOT0, apertar RESET, soltar BOOT0. O STM32 aparece no próprio RK3328 como
`0483:df11`:

```bash
dfu-util -l
# (opcional) cópia de segurança do bootloader de fábrica, 32 KiB
dfu-util -a 0 -d 0483:df11 -s 0x08000000:32768 -U boot.bin
# gravar o Klipper sem tocar no bootloader
dfu-util -a 0 -d 0483:df11 -s 0x08008000:leave -D klipper.bin
```

### Voltar ao firmware de fábrica

O bootloader de fábrica não foi copiado antes da troca (o DFU não entrou).
Pelo DFU: gravar `out/katapult-mainboard/katapult.bin` em `0x08000000` (ou
`firmware/dfu_mainboard.sh`, que também copia a flash) e o Klipper em
`0x08008000`; o firmware original de fábrica (aplicação) está em
`Arquivos Originais/mks_skipr_mini.bin`.

## Console de recuperação (USB-C "H-USB")

A USB-C ao lado do slot M-TF é um conversor USB-serial ligado à UART2 do
RK3328 (console do Armbian, 1500000 baud). Com um cabo USB-C no PC dá para
entrar no sistema mesmo sem rede (PuTTY: Serial, porta COM, 1500000).
