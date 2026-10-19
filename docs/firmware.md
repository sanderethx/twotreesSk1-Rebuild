# Firmwares das placas

Compilar na impressora (ou no PC, com o mesmo Klipper):

```bash
~/sk1/firmware/build_fw.sh mainboard   # out/mainboard/klipper.bin
~/sk1/firmware/build_fw.sh katapult    # out/katapult/katapult.uf2   (1x)
~/sk1/firmware/build_fw.sh toolhead    # out/toolhead/klipper.bin
```

Sempre com a impressora **parada**. Depois de atualizar o Klipper pelo Mainsail,
recompilar e regravar as duas placas.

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
sudo systemctl stop klipper
python3 ~/katapult/scripts/flashtool.py -d /dev/ttyS0 -b 250000 -r   # pede o Katapult
python3 ~/katapult/scripts/flashtool.py -d /dev/ttyS0 -b 250000 -f ~/sk1/firmware/out/toolhead/klipper.bin
sudo systemctl start klipper
```

Se o Klipper da toolhead não responder, entrar no Katapult com **duplo clique em
Reset** e repetir a segunda linha.

### Plano B (sem Katapult)

`build_fw.sh toolhead-nobootloader` gera `klipper.uf2`; gravar pelo modo BOOT
(passos 1, 2 e copiar o `.uf2`).

## Placa-mãe (STM32F401, bootloader de 32 KiB em 0x08000000)

O firmware começa em `0x08008000`; o bootloader de fábrica fica intacto.

**Método a confirmar na placa.** O nome do arquivo de fábrica
(`mks_skipr_mini.bin`) indica o método Makerbase: copiar o firmware com esse
nome para um cartão na própria placa-mãe e religar.

1. Verificar se a placa-mãe tem slot de cartão próprio (diferente do microSD da MKS PI).
2. Se tiver: cartão FAT32, `out/mainboard/klipper.bin` renomeado para
   `mks_skipr_mini.bin`, religar e conferir se o arquivo foi renomeado/consumido.
3. Se não tiver: modo DFU do STM32 (BOOT0 + USB), gravando em `0x08008000`:
   `dfu-util -a 0 -d 0483:df11 -s 0x08008000:leave -D klipper.bin`.

Voltar ao firmware de fábrica: o mesmo método com
`Arquivos Originais/mks_skipr_mini.bin`.
